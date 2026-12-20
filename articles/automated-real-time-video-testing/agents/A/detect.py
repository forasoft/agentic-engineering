#!/usr/bin/env python3
"""
detect.py - media-content checks (M1..M8) for a received video-call capture.

Usage:
  python3 detect.py --capture C --ref R [--send-log S --arrivals A] --out result.json

Everything is measured from the decoded content (luma frames and PCM audio):

  * Every displayed frame of the capture is identified by the frame-number barcode
    burnt into the test source (top strip).  That gives a per-frame "source frame
    number" n, which is used for freeze detection (same n == no new content, so codec
    noise on a repeated picture cannot hide a freeze), for frame-rate / continuity
    counting, and to align each received frame with ref frame n for SSIM.
  * The flash square and the 1 kHz beep give the A/V sync marker pairs.
  * For live runs (MPEG-TS) the transport stream is parsed directly to find the byte
    offset of the TS packet that starts each video PES (= start of an access unit),
    which is then mapped to a UDP datagram via capture_arrivals.csv.

Only python3 + numpy + ffmpeg/ffprobe are used.
"""
import argparse
import csv
import json
import re
import subprocess
import sys
import tempfile

import numpy as np

W, H = 640, 360
FPS = 30.0
N_SRC = 1200            # source frames in ref.mkv
SR = 48000              # audio sample rate we decode at

# ---- thresholds straight from REQUIREMENTS.md -----------------------------------
FREEZE_MAX_S = 0.500     # M1: frozen for >= 500 ms fails
BLACK_MAX_S = 0.200      # M2: black for >= 200 ms fails
MIN_DISTINCT_PER_S = 25  # M3
SSIM_MIN = 0.50          # M4: 1 s mean must stay >= 0.50
SSIM_MAX_DROP = 0.20     # M4: ... and never > 0.20 below the run median
AV_LEAD_MAX = 0.045      # M5: audio may lead video by <= 45 ms
AV_LAG_MAX = 0.125       # M5: audio may lag video by <= 125 ms
SILENCE_DBFS = -50.0     # M6
SILENCE_MAX_S = 0.200    # M6
MISSING_MAX_FRAC = 0.01  # M7
LAT_P95_MAX = 0.150      # M8
LAT_GROWTH_MAX = 0.050   # M8

# ---- implementation constants (not in the spec; chosen with wide margins) --------
BLACK_LUMA = 24.0        # content-area mean luma (0..255) below this = "nearly black"
                         # (test content mean is ~90; 24 is ~-11 dB under it)
STILL_MAD = 1.0          # mean |diff| of luma below this = same picture (only used when
                         # the barcode is unreadable; codec noise on moving content >> 1)
FLASH_WHITE = 128.0      # flash square mean luma above this = flash "on"
MIN_MARKER_FRAC = 0.90   # M5: at least 90 % of the 40 marker pairs must be measurable


# =================================================================================
# helpers: running ffmpeg / ffprobe
# =================================================================================
def run(cmd):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout


def decode_video(path, with_pts=False):
    """Decode every video frame (no frame-rate conversion) as uint8 HxW luma.

    With with_pts=True the presentation timestamps are taken from the *same* decode
    via the showinfo filter (so frames and timestamps can never get out of step, even
    when the decoder drops corrupt frames).  Returns (frames, pts_ticks, pts_seconds).
    """
    vf = ('showinfo,' if with_pts else '') + 'scale=%d:%d' % (W, H)
    with tempfile.TemporaryFile() as err:
        p = subprocess.Popen(['ffmpeg', '-hide_banner', '-nostats', '-v', 'info', '-copyts', '-i', path,
                              '-map', '0:v:0', '-fps_mode', 'passthrough', '-vf', vf,
                              '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
                             stdout=subprocess.PIPE, stderr=err)
        n = W * H
        frames = []
        while True:
            b = p.stdout.read(n)
            if len(b) < n:
                break
            frames.append(np.frombuffer(b, np.uint8).reshape(H, W))
        p.wait()
        err.seek(0)
        log = err.read().decode('utf-8', 'replace')
    ticks, secs = [], []
    if with_pts:
        for m in re.finditer(r'Parsed_showinfo.*? n:\s*(\d+) pts:\s*(\S+)\s+pts_time:\s*(\S+)', log):
            try:
                ticks.append(int(m.group(2))); secs.append(float(m.group(3)))
            except ValueError:
                ticks.append(None); secs.append(None)
    return frames, ticks, secs


def decode_audio(path):
    """Decode audio and place it on the container timeline.

    Returns (samples float64, t_first) where samples[i] is at t_first + i/SR.
    Decoded frames are laid end-to-end, but whenever a frame's PTS is more than 5 ms
    after where the previous frame ended (lost packets with a timestamp gap) the hole
    is filled with zeros, so a dropout really shows up as silence.

    Opus start padding: in Matroska the 312-sample pre-skip is signalled and trimmed by
    the decoder (stream starts at -6.5 ms, first output frame is 648 samples at t=0).
    In MPEG-TS it is not trimmed, but the muxer shifted the whole programme by the same
    6.5 ms (video starts at 0.0065), so laying samples out from the first audio PTS
    keeps A/V aligned in both cases; the 6.5 ms of padding is far below every audio
    threshold, so nothing else needs to be done about it.
    """
    out = run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries',
               'frame=best_effort_timestamp_time,nb_samples', '-of', 'csv=p=0', path]).decode()
    fr = []
    for line in out.splitlines():
        parts = line.strip().split(',')
        if len(parts) < 2:
            continue
        try:
            fr.append((float(parts[0]), int(parts[1])))
        except ValueError:
            fr.append((None, int(parts[1]) if parts[1].isdigit() else 0))
    pcm = np.frombuffer(run(['ffmpeg', '-v', 'error', '-i', path, '-map', '0:a:0',
                             '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-']),
                        np.float32).astype(np.float64)
    if not fr or sum(n for _, n in fr) != len(pcm):
        # cannot map frames to samples: assume contiguous from the first timestamp
        t0 = fr[0][0] if fr and fr[0][0] is not None else 0.0
        return pcm, t0
    t_first = next((t for t, _ in fr if t is not None), 0.0)
    pieces, cursor, pos = [], 0, 0          # cursor: samples written so far
    for t, n in fr:
        if t is not None:
            want = int(round((t - t_first) * SR))
            if want - cursor > int(0.005 * SR):
                pieces.append(np.zeros(want - cursor)); cursor = want
        pieces.append(pcm[pos:pos + n]); pos += n; cursor += n
    return np.concatenate(pieces) if pieces else pcm, t_first


# =================================================================================
# per-frame measurements
# =================================================================================
BIT_X = [8 + 12 * i + 6 for i in range(3)] + [44 + 24 * i + 12 for i in range(24)]


def read_barcode(f):
    """Return source frame number from the barcode, or None if it is not clean.

    Samples the centre of each block (rows 8..23, 10 px wide).  The guard blocks give
    the black / white levels; every bit must be clearly on one side of the midpoint
    (> 25 % of the contrast away), otherwise the frame is treated as unreadable.
    """
    strip = f[8:24].astype(np.float32)
    m = np.array([strip[:, c - 5:c + 5].mean() for c in BIT_X])
    black = (m[0] + m[2]) / 2.0
    white = m[1]
    contrast = white - black
    if contrast < 100 or abs(m[0] - m[2]) > 0.25 * contrast:
        return None
    mid = (white + black) / 2.0
    bits = m[3:]
    if np.any(np.abs(bits - mid) < 0.25 * contrast):
        return None
    val = int(((bits > mid).astype(np.int64) << np.arange(23, -1, -1)).sum())
    return val if val < N_SRC else None


def ssim_luma(a, b):
    """SSIM on luma, 8x8 windows on a 4-px grid (the libavfilter 'ssim' scheme)."""
    x = a.astype(np.float64); y = b.astype(np.float64)
    def w8(v):
        s = v.reshape(H // 4, 4, W // 4, 4).sum(axis=(1, 3))
        return (s[:-1, :-1] + s[1:, :-1] + s[:-1, 1:] + s[1:, 1:]) / 64.0
    mx, my = w8(x), w8(y)
    vx = w8(x * x) - mx * mx
    vy = w8(y * y) - my * my
    cxy = w8(x * y) - mx * my
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    s = ((2 * mx * my + c1) * (2 * cxy + c2)) / ((mx * mx + my * my + c1) * (vx + vy + c2))
    return float(s.mean())


# =================================================================================
# generic run helpers
# =================================================================================
def runs(mask):
    """[(start_idx, end_idx_exclusive)] of True runs in a boolean array."""
    m = np.concatenate([[False], np.asarray(mask, bool), [False]])
    d = np.diff(m.astype(np.int8))
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


# =================================================================================
# TS parsing for M8
# =================================================================================
def ts_video_pes_offsets(path):
    """Map PES PTS (90 kHz, 33 bit) -> byte offset of the TS packet starting that PES,
    for the H.264 video elementary stream."""
    data = np.fromfile(path, np.uint8)
    # find sync: first offset where 0x47 repeats every 188 bytes
    start = 0
    while start < 188 and not all(start + k * 188 < len(data) and data[start + k * 188] == 0x47
                                   for k in range(5)):
        start += 1
    pmt_pid, vpid = None, None
    res = {}
    nb = (len(data) - start) // 188
    for i in range(nb):
        off = start + i * 188
        pkt = data[off:off + 188]
        if pkt[0] != 0x47:
            continue
        pusi = (pkt[1] >> 6) & 1
        pid = ((int(pkt[1]) & 0x1F) << 8) | int(pkt[2])
        afc = (pkt[3] >> 4) & 3
        p = 4
        if afc & 2:
            p += 1 + int(pkt[4])
        if not (afc & 1) or p >= 188:
            continue
        pl = pkt[p:]
        if pid == 0 and pusi and pmt_pid is None:          # PAT
            sec = pl[1 + int(pl[0]):]
            slen = ((int(sec[1]) & 0x0F) << 8) | int(sec[2])
            for j in range(8, 3 + slen - 4, 4):
                prog = (int(sec[j]) << 8) | int(sec[j + 1])
                if prog != 0:
                    pmt_pid = ((int(sec[j + 2]) & 0x1F) << 8) | int(sec[j + 3]); break
        elif pid == pmt_pid and pusi and vpid is None:     # PMT
            sec = pl[1 + int(pl[0]):]
            slen = ((int(sec[1]) & 0x0F) << 8) | int(sec[2])
            pil = ((int(sec[10]) & 0x0F) << 8) | int(sec[11])
            j = 12 + pil
            while j < 3 + slen - 4:
                st = int(sec[j]); epid = ((int(sec[j + 1]) & 0x1F) << 8) | int(sec[j + 2])
                eil = ((int(sec[j + 3]) & 0x0F) << 8) | int(sec[j + 4])
                if st in (0x1B, 0x24) and vpid is None:     # H.264 (or HEVC)
                    vpid = epid
                j += 5 + eil
        elif vpid is not None and pid == vpid and pusi:
            if len(pl) >= 14 and pl[0] == 0 and pl[1] == 0 and pl[2] == 1 and (pl[7] & 0x80):
                b = [int(v) for v in pl[9:14]]
                pts = (((b[0] >> 1) & 7) << 30) | (b[1] << 22) | ((b[2] >> 1) << 15) | \
                      (b[3] << 7) | (b[4] >> 1)
                res.setdefault(pts, off)
    return res


# =================================================================================
# main analysis
# =================================================================================
def analyse(args):
    checks = {}

    # ---------------- reference: luma of all 1200 source frames --------------------
    ref, _, _ = decode_video(args.ref)
    nref = min(len(ref), N_SRC)

    # ---------------- capture video: decode + timestamps --------------------------
    frames, ticks, pts = decode_video(args.capture, with_pts=True)
    nf = len(frames)
    if nf == 0:
        raise RuntimeError('no decodable video in capture')
    if len(pts) != nf:                       # should not happen; pad defensively
        pts = (pts + [None] * nf)[:nf]
        ticks = (ticks + [None] * nf)[:nf]
    t = np.zeros(nf)
    for i in range(nf):                      # missing timestamp -> previous + 1/30 s
        t[i] = pts[i] if pts[i] is not None else ((t[i - 1] + 1 / FPS) if i else 0.0)
    order = np.argsort(t, kind='stable')     # display order
    t = t[order]
    frames = [frames[k] for k in order]
    ticks = [ticks[k] for k in order]

    # ---------------- per-frame measurements ---------------------------------------
    codes_arr = np.array([(lambda c: -1 if c is None else c)(read_barcode(f)) for f in frames])
    cmeans = np.array([f[32:].mean() for f in frames])             # picture below the strip
    flash = np.array([f[295:345, 575:625].mean() for f in frames])  # inside the 60x60 square
    still = [False] + [float(np.abs(frames[i][32:].astype(np.int16) - frames[i - 1][32:]).mean())
                       < STILL_MAD for i in range(1, nf)]

    # ---------------- capture audio ------------------------------------------------
    audio, ta0 = decode_audio(args.capture)
    ta_end = ta0 + len(audio) / SR

    # media timeline of the receiver
    t_start = min(t[0], ta0)
    tv_end = t[-1] + 1 / FPS
    t_end = max(tv_end, ta_end)
    # how long each frame stays on screen: until the next frame; the last one until
    # the end of the media (a video stream that stops early shows a frozen picture)
    shown_until = np.append(t[1:], t_end)

    # ---------------- M1 freeze ----------------------------------------------------
    # content identity: barcode value; frames with an unreadable barcode are "the same
    # picture" as the previous one only if they are also pixel-identical (MAD < 1).
    same_as_prev = np.zeros(nf, bool)
    for i in range(1, nf):
        if codes_arr[i] >= 0 and codes_arr[i - 1] >= 0:
            same_as_prev[i] = codes_arr[i] == codes_arr[i - 1]
        else:
            same_as_prev[i] = still[i]
    # a freeze is a run of frames with no new content: start = first frame of the run,
    # end = when a frame with new content is displayed (or media end)
    new_idx = np.flatnonzero(~same_as_prev)
    hold = np.append(t[new_idx[1:]], t_end) - t[new_idx]
    k = int(np.argmax(hold))
    freeze_max = round(float(hold[k]), 4)   # ms-rounded PTS: avoid float fuzz
    checks['freeze'] = dict(
        **{'pass': bool(freeze_max < FREEZE_MAX_S), 'value': round(freeze_max, 3)},
        detail='longest time without new content %.0f ms at t=%.3f s (limit < %d ms)' %
               (freeze_max * 1000, t[new_idx[k]], FREEZE_MAX_S * 1000))

    # ---------------- M2 black -----------------------------------------------------
    black = cmeans < BLACK_LUMA
    black_runs = []
    if t[0] - t_start > 0:                     # nothing rendered yet == black screen
        black_runs.append((t_start, t[0]))
    for a, b in runs(black):
        black_runs.append((t[a], shown_until[b - 1]))
    black_max, black_at = 0.0, None
    for a, b in black_runs:
        if b - a > black_max:
            black_max, black_at = b - a, a
    black_max = round(black_max, 4)
    checks['black'] = {
        'pass': bool(black_max < BLACK_MAX_S), 'value': round(black_max, 3),
        'detail': 'longest black interval %.0f ms%s; %d black frames (content mean luma < %g)' %
                  (black_max * 1000, (' at t=%.3f s' % black_at) if black_at is not None else '',
                   int(black.sum()), BLACK_LUMA)}

    # ---------------- M3 frame rate ------------------------------------------------
    # sliding 1 s windows [s, s+1) started at every frame time and just after it
    # (the minimum of a step function over sliding windows occurs at those points)
    starts = np.unique(np.concatenate([t, t + 1e-6]))
    starts = starts[starts + 1.0 <= tv_end + 1e-9]
    if len(starts) == 0:
        starts = np.array([t[0]])
    lo = np.searchsorted(t, starts, 'left'); hi = np.searchsorted(t, starts + 1.0, 'left')
    distinct = np.array([len(set(codes_arr[a:b][codes_arr[a:b] >= 0].tolist())) for a, b in zip(lo, hi)])
    k = int(np.argmin(distinct))
    checks['frame_rate'] = {
        'pass': bool(distinct[k] >= MIN_DISTINCT_PER_S), 'value': int(distinct[k]),
        'detail': 'min distinct source frames in any 1 s window = %d at t=%.3f s (need >= %d); median %d' %
                  (distinct[k], starts[k], MIN_DISTINCT_PER_S, int(np.median(distinct)))}

    # ---------------- M4 quality (SSIM vs aligned reference frame) -----------------
    # alignment: barcode value; for unreadable frames, extrapolate from the nearest
    # readable frame using the timestamp difference at 30 fps.
    good = np.flatnonzero(codes_arr >= 0)
    aligned = codes_arr.copy()
    if len(good):
        for i in np.flatnonzero(codes_arr < 0):
            j = good[np.argmin(np.abs(good - i))]
            aligned[i] = int(np.clip(codes_arr[j] + round((t[i] - t[j]) * FPS), 0, nref - 1))
    else:
        aligned = np.clip(np.round((t - t[0]) * FPS).astype(int), 0, nref - 1)
    ssim = np.array([ssim_luma(frames[i], ref[aligned[i]]) for i in range(nf)])
    med = float(np.median(ssim))
    win_mean = np.array([ssim[a:b].mean() if b > a else np.nan for a, b in zip(lo, hi)])
    k = int(np.nanargmin(win_mean))
    wmin = float(win_mean[k])
    q_pass = wmin >= SSIM_MIN and (med - wmin) <= SSIM_MAX_DROP
    checks['quality'] = {
        'pass': bool(q_pass), 'value': round(wmin, 4),
        'detail': 'min 1 s mean SSIM(Y) %.4f at t=%.3f s; run median %.4f (drop %.4f); '
                  'need >= %.2f and drop <= %.2f' % (wmin, starts[k], med, med - wmin,
                                                    SSIM_MIN, SSIM_MAX_DROP)}

    # ---------------- M5 A/V sync --------------------------------------------------
    # video markers: flash onsets (white after non-white).  The marker time is the
    # display time of source frame 30k; if 30k itself was not shown but 30k+1/30k+2 was
    # (frame drop), its time is back-extrapolated by 1/30 s per frame so a dropped frame
    # is not mis-reported as a sync error (drops are M7's business).
    white = flash > FLASH_WHITE
    vmark = {}
    for i in range(nf):
        if white[i] and (i == 0 or not white[i - 1]):
            c = codes_arr[i]
            if c >= 0 and c % 30 <= 2:
                kk = c // 30; tv = t[i] - (c % 30) / FPS
            else:
                kk = int(round(t[i] - t[0])); tv = t[i]
            vmark.setdefault(kk, tv)
    # audio markers: 1 kHz beep envelope (zero-phase FFT band-pass 800-1200 Hz + analytic
    # magnitude); onset = first sample reaching half of that beep's peak
    n = len(audio)
    nfft = 1 << int(np.ceil(np.log2(max(n, 2))))
    X = np.fft.fft(audio, nfft)
    fr = np.fft.fftfreq(nfft, 1 / SR)
    env = np.abs(np.fft.ifft(X * ((fr > 800) & (fr < 1200)) * 2.0))[:n]
    del X
    above = env > 0.05                          # ~ -26 dBFS: way over tone leakage
    amark = {}
    for a, b in runs(above):
        if (b - a) < 0.020 * SR:                # a real beep is 50 ms long
            continue
        pk = env[a:b].max()
        s0 = max(0, a - int(0.01 * SR))
        on = s0 + int(np.argmax(env[s0:b] >= 0.5 * pk))
        ta = ta0 + on / SR
        amark.setdefault(int(round(ta - ta0)), ta)
    offs = []
    for kk, tv in sorted(vmark.items()):
        if kk in amark:
            offs.append((kk, amark[kk] - tv))   # > 0: audio lags video
    expected = min(N_SRC // 30, int(np.floor(min(tv_end, ta_end) - t_start - 1e-3)) + 1)
    if offs:
        o = np.array([x for _, x in offs])
        worst_lead, worst_lag = float(-o.min()), float(o.max())
        ok = (o.min() >= -AV_LEAD_MAX) and (o.max() <= AV_LAG_MAX)
        enough = len(offs) >= MIN_MARKER_FRAC * max(expected, 1)
        bad = [(int(kk), round(float(x) * 1000, 1)) for kk, x in offs if x < -AV_LEAD_MAX or x > AV_LAG_MAX]
        worst = float(o[np.argmax(np.abs(o))])
        checks['av_sync'] = {
            'pass': bool(ok and enough), 'value': round(worst * 1000, 1),
            'detail': '%d/%d markers measured; offset (audio-video) min %.1f ms, max %.1f ms, '
                      'median %.1f ms; allowed lead <= %d ms, lag <= %d ms%s%s' %
                      (len(offs), expected, o.min() * 1000, o.max() * 1000,
                       np.median(o) * 1000, AV_LEAD_MAX * 1000, AV_LAG_MAX * 1000,
                       ('; out of range (k, ms): %s' % bad[:10]) if bad else '',
                       '' if enough else '; too few measurable markers')}
    else:
        checks['av_sync'] = {'pass': False, 'value': None,
                             'detail': 'no sync marker pair could be measured '
                                       '(%d flash onsets, %d beeps)' % (len(vmark), len(amark))}

    # ---------------- M6 audio gap -------------------------------------------------
    # RMS over a 10 ms window every 1 ms; dBFS per AES17 (full-scale sine = 0 dBFS,
    # i.e. RMS * sqrt(2)), so the -30 dBFS tone reads -30.  Audio missing at either end
    # of the media timeline counts as silence.
    pre = int(round((ta0 - t_start) * SR)); post = int(round((t_end - ta_end) * SR))
    full = np.concatenate([np.zeros(max(pre, 0)), audio, np.zeros(max(post, 0))])
    win, hop = int(0.010 * SR), int(0.001 * SR)
    c2 = np.concatenate([[0.0], np.cumsum(full * full)])
    idx = np.arange(0, max(len(full) - win, 0) + 1, hop)
    rms = np.sqrt(np.maximum(c2[idx + win] - c2[idx], 0) / win)
    db = 20 * np.log10(np.maximum(rms * np.sqrt(2), 1e-12))
    silent = db < SILENCE_DBFS
    gap_max, gap_at = 0.0, None
    for a, b in runs(silent):
        d = (b - a - 1) * hop / SR + win / SR    # span covered by the silent windows
        if d > gap_max:
            gap_max, gap_at = d, t_start + idx[a] / SR
    gap_max = round(gap_max, 4)
    checks['audio_gap'] = {
        'pass': bool(gap_max < SILENCE_MAX_S), 'value': round(gap_max, 3),
        'detail': 'longest silence (< %g dBFS) %.0f ms%s; audio level median %.1f dBFS' %
                  (SILENCE_DBFS, gap_max * 1000,
                   (' at t=%.3f s' % gap_at) if gap_at is not None else '', float(np.median(db)))}

    # ---------------- M7 continuity ------------------------------------------------
    # a source frame counts as delivered if at least one displayed frame carries its
    # barcode cleanly; dropped or undecodable (corrupt barcode) frames are missing.
    seen = set(codes_arr[codes_arr >= 0].tolist())
    missing = sorted(set(range(N_SRC)) - seen)
    frac = len(missing) / N_SRC
    checks['continuity'] = {
        'pass': bool(frac <= MISSING_MAX_FRAC), 'value': len(missing),
        'detail': '%d of %d source frames missing/undecodable (%.2f%%, limit %.0f%%)%s; '
                  '%d displayed frames, %d with unreadable barcode' %
                  (len(missing), N_SRC, frac * 100, MISSING_MAX_FRAC * 100,
                   (' e.g. %s' % missing[:10]) if missing else '', nf, int((codes_arr < 0).sum()))}

    # ---------------- M8 latency ---------------------------------------------------
    if args.send_log and args.arrivals:
        checks['latency'] = latency_check(args, codes_arr, ticks)
    else:
        checks['latency'] = {'pass': None, 'detail': 'not a live run'}

    order_keys = ['freeze', 'black', 'frame_rate', 'quality', 'av_sync', 'audio_gap',
                  'continuity', 'latency']
    checks = {k: checks[k] for k in order_keys}
    overall = all(c['pass'] is not False for c in checks.values())
    return {'pass': bool(overall), 'checks': checks}


def latency_check(args, codes_arr, ticks):
    handoff = {}
    with open(args.send_log) as fh:
        for row in csv.DictReader(fh):
            handoff[int(row['frame'])] = float(row['handoff_wallclock'])
    offs, arr = [], []
    with open(args.arrivals) as fh:
        for row in csv.DictReader(fh):
            offs.append(int(row['byte_offset'])); arr.append(float(row['arrival_wallclock']))
    offs = np.array(offs); arr = np.array(arr)
    o = np.argsort(offs, kind='stable'); offs, arr = offs[o], arr[o]
    pes = ts_video_pes_offsets(args.capture)
    lat = {}
    unmapped = 0
    for c, tk in zip(codes_arr, ticks):
        if c < 0 or c in lat or c not in handoff:
            continue
        pos = pes.get(tk % (1 << 33)) if tk is not None else None
        if pos is None:
            unmapped += 1; continue
        d = int(np.searchsorted(offs, pos, 'right')) - 1
        if d < 0:
            unmapped += 1; continue
        lat[int(c)] = arr[d] - handoff[c]
    if not lat:
        return {'pass': False, 'value': None, 'detail': 'could not map any frame to a datagram'}
    ns = np.array(sorted(lat)); lv = np.array([lat[n] for n in ns])
    p95 = float(np.percentile(lv, 95))
    first = lv[ns < 10 * FPS]; last = lv[ns >= N_SRC - 10 * FPS]
    if len(first) and len(last):
        growth = float(np.median(last) - np.median(first))
    else:
        growth = float('inf')
    ok = p95 <= LAT_P95_MAX and growth <= LAT_GROWTH_MAX
    return {'pass': bool(ok), 'value': round(p95 * 1000, 1),
            'detail': 'p95 %.1f ms (limit %d), median %.1f ms, max %.1f ms; growth last10s-first10s '
                      '%.1f ms (limit %d); %d frames measured, %d unmapped' %
                      (p95 * 1000, LAT_P95_MAX * 1000, np.median(lv) * 1000, lv.max() * 1000,
                       growth * 1000, LAT_GROWTH_MAX * 1000, len(lv), unmapped)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    ap.add_argument('--capture', required=True)
    ap.add_argument('--ref', required=True)
    ap.add_argument('--send-log')
    ap.add_argument('--arrivals')
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    try:
        result = analyse(args)
    except Exception as e:   # a capture we cannot analyse is a failed build
        keys = ['freeze', 'black', 'frame_rate', 'quality', 'av_sync', 'audio_gap',
                'continuity', 'latency']
        result = {'pass': False, 'error': repr(e),
                  'checks': {k: {'pass': False, 'value': None, 'detail': 'analysis error: %r' % e}
                             for k in keys}}
        if not (args.send_log and args.arrivals):
            result['checks']['latency'] = {'pass': None, 'detail': 'not a live run'}
    with open(args.out, 'w') as fh:
        json.dump(result, fh, indent=2)
    for k, c in result['checks'].items():
        print('%-11s %-5s %s' % (k, {True: 'PASS', False: 'FAIL', None: 'n/a'}[c['pass']], c['detail']))
    print('OVERALL', 'PASS' if result['pass'] else 'FAIL')
    sys.exit(0 if result['pass'] else 1)


if __name__ == '__main__':
    main()
