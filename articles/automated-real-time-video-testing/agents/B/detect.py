#!/usr/bin/env python3
"""
detect.py - media-content checks (M1..M8) for a video-call build.

Usage:
  python3 detect.py --capture C --ref R [--send-log S --arrivals A] --out result.json

Everything is measured on the decoded content:
  * video is decoded once with ffmpeg to 8-bit luma (gray) frames, keeping the original
    timestamps (-copyts, passthrough frame timing); per-frame pts come from `showinfo`.
  * every received frame is identified by reading the frame-number barcode in its top strip;
    the reference frame it shows is then ref[n] (alignment for SSIM, continuity, frame rate).
  * audio is decoded to float PCM; every decoded audio frame is placed on a timeline at its own
    pts (from ffprobe), so container-level holes become real silence and the Opus pre-skip is
    handled exactly as the container signals it (see av_sync notes below).

Only python3 + numpy + ffmpeg/ffprobe are used.
"""
import argparse
import bisect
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

# ---------------------------------------------------------------- thresholds from the spec
FREEZE_MAX_S = 0.500     # M1: frozen for >= 500 ms fails
BLACK_MAX_S = 0.200      # M2: black for >= 200 ms fails
MIN_DISTINCT_PER_S = 25  # M3
SSIM_FLOOR = 0.50        # M4: every 1-s mean >= 0.50
SSIM_MAX_DROP = 0.20     # M4: and never more than 0.20 below the run median
AV_MAX_LEAD = 0.045      # M5: audio ahead of video by at most 45 ms
AV_MAX_LAG = 0.125       # M5: audio behind video by at most 125 ms
SILENCE_DBFS = -50.0     # M6
SILENCE_MAX_S = 0.200    # M6
MAX_MISSING_FRAC = 0.01  # M7
LAT_P95_MAX = 0.150      # M8
LAT_GROWTH_MAX = 0.050   # M8

# ------------------------------------------------------- implementation (non-spec) constants
BLACK_MEAN = 30.0        # a frame is "black or nearly black": picture mean luma <= 30 ...
BLACK_P95 = 50.0         # ... and 95% of its pixels <= 50 (normal content has mean ~95)
CONTENT_DIFF = 1.0       # 8x8-block-mean diff used only when barcodes are unreadable
FLASH_ON = 137.0         # flash square: white ~255, dark ~20 -> midpoint
AV_PAIR_WINDOW = 0.5     # beep/flash pairing window (marker period is 1 s)
AV_MIN_MARKERS = 36      # assumption: >= 90% of the 40 markers must be measurable
SIL_WIN_S = 0.010        # RMS window for silence detection
AUD_PTS_TOL = 0.003      # audio pts vs sample-count disagreement tolerated as rounding


# ============================================================================ decoding
def decode_video(path):
    """Decode all frames to gray uint8 (N,H,W) + presentation timestamps (s)."""
    with tempfile.TemporaryFile() as err:
        cmd = ['ffmpeg', '-hide_banner', '-nostdin', '-copyts', '-i', path, '-map', '0:v:0',
               '-vf', 'showinfo', '-fps_mode', 'passthrough',
               '-f', 'rawvideo', '-pix_fmt', 'gray', '-s', f'{W}x{H}', 'pipe:1']
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err)
        raw = p.stdout.read()
        p.wait()
        err.seek(0)
        log = err.read().decode(errors='replace')
    n = len(raw) // (W * H)
    frames = np.frombuffer(raw, np.uint8, count=n * W * H).reshape(n, H, W)
    pts = [float(x) for x in re.findall(r'\] n:\s*\d+\s+pts:\s*-?\d+\s+pts_time:\s*([-\d.e+]+)', log)]
    pts = np.array(pts[:n], dtype=np.float64)
    if len(pts) < n:   # should not happen; fall back to nominal timing
        pts = np.concatenate([pts, (pts[-1] if len(pts) else 0) + np.arange(1, n - len(pts) + 1) / FPS])
    return frames, pts


def decode_audio(path):
    """Return (samples float32 on a gap-aware timeline, t0 = time of sample 0, ok flag).

    ffprobe gives pts + nb_samples of every decoded audio frame; ffmpeg gives the same decoded
    samples concatenated. Each frame is written at its own pts, so missing packets / pts holes
    become zeros (= silence) instead of silently collapsing the timeline.
    Opus pre-skip: in Matroska the demuxer signals it (initial_padding / negative start) and the
    decoder drops it and shifts pts accordingly; in MPEG-TS no pre-skip is signalled, the first
    pts refers to the first decoded sample (pre-roll included) and video pts carry the same
    offset. Using decoded-frame pts in both cases keeps audio and video on one clock.
    """
    dec =subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-copyts', '-i', path, '-map', '0:a:0',
                          '-f', 'f32le', '-ac', '1', '-ar', str(SR), 'pipe:1'], capture_output=True).stdout
    x = np.frombuffer(dec, np.float32)
    # pts + nb_samples of every decoded audio frame (key=value output: no field-order ambiguity)
    pr = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries',
                         'frame=best_effort_timestamp_time,nb_samples',
                         '-of', 'compact=p=0', path], capture_output=True, text=True)
    fr = []
    for line in pr.stdout.splitlines():
        d = dict(kv.split('=', 1) for kv in line.strip().split('|') if '=' in kv)
        try:
            fr.append((float(d['best_effort_timestamp_time']), int(d['nb_samples'])))
        except (KeyError, ValueError):
            continue
    if not fr or len(x) == 0:
        return x, 0.0, False
    if sum(f[1] for f in fr) != len(x):
        # cannot map samples to frames exactly (e.g. resampled); contiguous timeline at first pts
        return x, fr[0][0], False
    # Place frames contiguously while their pts agree with the running sample position within
    # AUD_PTS_TOL (Matroska stores 1 ms pts, so small rounding jitter is expected); a larger
    # disagreement is a real discontinuity: a forward jump leaves zeros (= silence, a gap),
    # a backward jump overwrites (overlap).
    t0 = fr[0][0]
    tol = int(AUD_PTS_TOL * SR)
    cur, pos, place = 0, 0, []
    for t, ns in fr:
        ideal = int(round((t - t0) * SR))
        if abs(ideal - cur) > tol:
            cur = max(0, ideal)
        place.append((cur, pos, ns))
        cur += ns
        pos += ns
    out = np.zeros(max(c + n for c, _, n in place), np.float32)
    for c, p0, ns in place:
        out[c:c + ns] = x[p0:p0 + ns]
    return out, t0, True


# ============================================================================ frame analysis
def _barcode_raw(frames):
    band = frames[:, 8:24, :].astype(np.float32).mean(axis=1)            # (N, W)
    blk = (band[:, 10:18].mean(1) + band[:, 34:42].mean(1)) / 2
    wht = band[:, 22:30].mean(1)
    bits = np.stack([band[:, 44 + 24 * i + 6:44 + 24 * i + 18].mean(1) for i in range(24)], 1)
    thr = (wht + blk) / 2
    rng = wht - blk
    margin = np.abs(bits - thr[:, None]).min(1) / np.maximum(rng, 1)
    val = ((bits > thr[:, None]) * (1 << np.arange(23, -1, -1))).sum(1)
    return val, rng, margin


def read_barcodes(frames, pts):
    """Decode the 24-bit frame number. Returns int array, -1 where unreadable.

    Strip layout (spec): from x=8 three 12-px guards black/white/black, then 24 bits of 24 px,
    rows 4..27. We sample the central rows (8..23) and the central 12 px of each block and
    derive the black/white levels from the guards.
    Tier 1 (strict): guard contrast > 100, every bit >= 25% of the contrast away from the
      threshold, value < 1200 (i.e. the 13 high bits are zero).
    Tier 2 (lenient, for blurred / heavily compressed strips): contrast > 40, margin > 6%,
      value < 1200 AND value within +-30 frames of what the nearest strict frame's pts->n
      mapping predicts (plausibility against the timeline). Anything else is unreadable.
    """
    val, rng, margin = _barcode_raw(frames)
    strict = (rng > 100) & (margin > 0.25) & (val < N_SRC)
    codes = np.where(strict, val, -1).astype(np.int64)
    si = np.flatnonzero(strict)
    if len(si):
        for i in np.flatnonzero(~strict):
            if not ((rng[i] > 40) & (margin[i] > 0.06) & (val[i] < N_SRC)):
                continue
            k = si[np.argmin(np.abs(pts[si] - pts[i]))]
            pred = codes[k] + (pts[i] - pts[k]) * FPS
            if abs(val[i] - pred) <= 30:
                codes[i] = val[i]
    return codes


def picture_stats(frames):
    """Per-frame stats on the picture area below the barcode strip (rows 32..359)."""
    pic = frames[:, 32:, :]
    mean = pic.reshape(len(frames), -1).mean(1)
    # 95th percentile via histogram (fast)
    p95 = np.empty(len(frames))
    for i in range(len(frames)):
        h = np.bincount(pic[i].ravel(), minlength=256).cumsum()
        p95[i] = np.searchsorted(h, 0.95 * h[-1])
    blocks = pic.astype(np.float32).reshape(len(frames), (H - 32) // 8, 8, W // 8, 8).mean((2, 4))
    flash = frames[:, 300:340, 580:620].reshape(len(frames), -1).mean(1)   # inside 570..629 x 290..349
    return mean, p95, blocks, flash


def _box7(a):
    """Mean over a 7x7 window ('valid' region): separable sum of 7 shifted views. float32 is
    exact enough here (sums of <= 49 values) and ~3x faster than float64 integral images."""
    h = a[..., 0:-6] + a[..., 1:-5] + a[..., 2:-4] + a[..., 3:-3] + a[..., 4:-2] + a[..., 5:-1] + a[..., 6:]
    v = (h[..., 0:-6, :] + h[..., 1:-5, :] + h[..., 2:-4, :] + h[..., 3:-3, :] + h[..., 4:-2, :]
         + h[..., 5:-1, :] + h[..., 6:, :])
    return v * np.float32(1 / 49.0)


def ssim_batch(x, y):
    """Mean SSIM (luma, 7x7 uniform window, K1=.01 K2=.03, L=255) for each pair in a batch."""
    x = x.astype(np.float32)
    y = y.astype(np.float32)
    mx, my = _box7(x), _box7(y)
    sxx = _box7(x * x) - mx * mx
    syy = _box7(y * y) - my * my
    sxy = _box7(x * y) - mx * my
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    s = ((2 * mx * my + c1) * (2 * sxy + c2)) / ((mx * mx + my * my + c1) * (sxx + syy + c2))
    return s.reshape(len(s), -1).mean(1, dtype=np.float64)


# ============================================================================ helpers
def runs(mask):
    """(start, end_exclusive) index pairs of consecutive True runs."""
    out, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def r3(v):
    return None if v is None else round(float(v), 3)


# ============================================================================ checks
def check_freeze(pts, t_end, codes, blocks):
    """M1. A frame carries new content when it shows a different source frame than the last
    readable one (barcode). Re-encoded/duplicated frames add codec noise but keep the same
    barcode, so they do not count as new. Only where a barcode is unreadable (corrupt/black
    frames) do we fall back to an 8x8-block-mean difference vs the previous frame, which
    averages away codec noise. Frozen time = time from a new-content frame to the next one
    (or to the end of the stream), on the presentation timeline, so pts holes count too."""
    n = len(pts)
    new = np.zeros(n, bool)
    last_code = None
    for i in range(n):
        if i == 0:
            new[i] = True
        elif codes[i] >= 0:
            new[i] = (codes[i] != last_code)
        else:
            new[i] = float(np.abs(blocks[i] - blocks[i - 1]).mean()) > CONTENT_DIFF
        if codes[i] >= 0:
            last_code = codes[i]
    idx = np.flatnonzero(new)
    bounds = np.append(pts[idx], t_end)
    dur = np.diff(bounds)
    k = int(np.argmax(dur))
    worst = float(dur[k])
    bad = [(round(float(pts[idx[j]]), 3), round(float(dur[j]), 3)) for j in np.flatnonzero(dur >= FREEZE_MAX_S)]
    return {"pass": bool(worst < FREEZE_MAX_S), "value": r3(worst),
            "detail": f"longest interval without new content {worst*1000:.0f} ms at t={pts[idx[k]]:.3f}s "
                      f"(limit < {FREEZE_MAX_S*1000:.0f} ms); frozen intervals >= limit: {bad[:10]}"}


def check_black(pts, t_end, mean, p95):
    """M2. Black/nearly black frame: picture mean luma <= 30 and 95th pct <= 50. Duration of a
    run = from the first black frame's pts to the next non-black frame's pts (or stream end)."""
    blk = (mean <= BLACK_MEAN) & (p95 <= BLACK_P95)
    nxt = np.append(pts[1:], t_end)
    worst, at, bad = 0.0, None, []
    for s, e in runs(blk):
        d = float(nxt[e - 1] - pts[s])
        if d > worst:
            worst, at = d, float(pts[s])
        if d >= BLACK_MAX_S:
            bad.append((round(float(pts[s]), 3), round(d, 3)))
    return {"pass": bool(worst < BLACK_MAX_S), "value": r3(worst),
            "detail": f"{int(blk.sum())} black frames; longest black interval {worst*1000:.0f} ms"
                      + (f" at t={at:.3f}s" if at is not None else "") + f" (limit < {BLACK_MAX_S*1000:.0f} ms); "
                      f"intervals >= limit: {bad[:10]}"}


def sliding_windows(pts, t_start, t_end):
    """Candidate 1-s windows [a, a+1) that lie inside the capture span. Window counts only
    change at frame timestamps, so windows starting at each frame and windows ending just
    after each frame cover the extremes."""
    eps = 1e-4
    starts = set()
    for t in pts:
        starts.add(t - eps)            # window starting at a frame
        starts.add(t + eps - 1.0)      # window ending right after a frame
        starts.add(t + eps)            # window starting right after a frame (excludes it)
    return sorted(a for a in starts if a >= t_start - 2 * eps and a + 1.0 <= t_end + 1e-6)


def check_frame_rate(pts, t_start, t_end, codes):
    """M3. In every 1-s window of the presentation timeline count distinct source frames
    (distinct readable barcodes) shown."""
    order = np.argsort(pts, kind='stable')
    ps, cs = pts[order], codes[order]
    worst, at = None, None
    for a in sliding_windows(ps, t_start, t_end):
        i0 = bisect.bisect_left(ps, a)
        i1 = bisect.bisect_left(ps, a + 1.0)
        c = cs[i0:i1]
        d = len(np.unique(c[c >= 0]))
        if worst is None or d < worst:
            worst, at = d, a
    if worst is None:
        return {"pass": False, "value": None, "detail": "capture shorter than 1 s"}
    return {"pass": bool(worst >= MIN_DISTINCT_PER_S), "value": int(worst),
            "detail": f"minimum distinct source frames in any 1-s window: {worst} "
                      f"(window starting t={at:.3f}s; need >= {MIN_DISTINCT_PER_S})"}


def compute_ssim(frames, pts, codes, ref):
    """SSIM of every received frame vs the reference frame it shows. Readable barcode -> ref[n].
    Unreadable barcode -> predict n from the pts->n mapping of readable frames and take the best
    SSIM over n-3..n+3 (generous to the build; a broken frame still scores low)."""
    n = len(frames)
    target = codes.copy()
    good = codes >= 0
    if good.any():
        off = float(np.median(codes[good] - pts[good] * FPS))
    else:
        off = 0.0
    out = np.zeros(n)
    B = 8              # small batches stay cache-friendly
    for s in range(0, n, B):
        idx = np.arange(s, min(n, s + B))
        gi = idx[good[idx]]
        if len(gi):
            out[gi] = ssim_batch(frames[gi], ref[codes[gi]])
        for i in idx[~good[idx]]:
            c = int(round(pts[i] * FPS + off))
            cand = np.clip(np.arange(c - 3, c + 4), 0, len(ref) - 1)
            sc = ssim_batch(np.repeat(frames[i:i + 1], len(cand), 0), ref[cand])
            out[i] = sc.max()
            target[i] = cand[int(np.argmax(sc))]
    return out, target


def check_quality(pts, t_start, t_end, ssim):
    """M4. Sliding 1-s mean of per-frame SSIM (windows fully inside the capture);
    every window mean must be >= 0.50 and >= (median per-frame SSIM of the run - 0.20)."""
    med = float(np.median(ssim))
    order = np.argsort(pts, kind='stable')
    ps, ss = pts[order], ssim[order]
    cs = np.concatenate([[0.0], np.cumsum(ss)])
    worst, at = None, None
    for a in sliding_windows(ps, t_start, t_end):
        i0 = bisect.bisect_left(ps, a)
        i1 = bisect.bisect_left(ps, a + 1.0)
        if i1 <= i0:
            continue        # no new frame in this second: a freeze/frame-rate matter, not quality
        m = (cs[i1] - cs[i0]) / (i1 - i0)
        if worst is None or m < worst:
            worst, at = m, a
    if worst is None:
        worst, at = float(ssim.mean()), t_start
    limit = max(SSIM_FLOOR, med - SSIM_MAX_DROP)
    return {"pass": bool(worst >= limit), "value": r3(worst),
            "detail": f"min 1-s mean SSIM {worst:.3f} (window at t={at:.3f}s); run median {med:.3f}; "
                      f"required >= max(0.50, median-0.20) = {limit:.3f}; per-frame min {ssim.min():.3f}"}


def beep_onsets(x, t0):
    """Onsets of the 1 kHz beeps. Complex demodulation at 1 kHz, 2 ms moving average ->
    envelope amplitude. The 300 Hz tone (-30 dBFS) leaks < 0.03, the beep is ~0.5. An onset is
    where the envelope first reaches half of that beep's own peak (level-independent); the time
    is corrected for the averaging window (half-filled window = onset)."""
    if len(x) < SR // 10:
        return np.array([])
    n = np.arange(len(x))
    z = x.astype(np.float64) * np.exp(-2j * np.pi * 1000.0 * n / SR)
    k = SR // 500                                          # 2 ms
    c = np.concatenate([[0], np.cumsum(z)])
    env = 2 * np.abs((c[k:] - c[:-k]) / k)
    above = env > 0.1                                      # well above tone leakage, below beep
    ons = []
    i = 0
    L = len(env)
    while i < L:
        j = np.argmax(above[i:]) + i if above[i:].any() else L
        if j >= L:
            break
        seg = env[j:j + int(0.06 * SR)]                    # beep lasts 50 ms
        pk = seg.max()
        half = np.argmax(env[max(0, j - k):j + len(seg)] >= 0.5 * pk) + max(0, j - k)
        ons.append(t0 + (half + k / 2.0) / SR)
        i = j + int(0.5 * SR)                              # refractory: markers are 1 s apart
    return np.array(ons)


def check_av_sync(pts, codes, flash, aud, t0):
    """M5. Video marker = first frame (in presentation order) where the flash square turns white
    after being dark; its pts is the video onset. Audio marker = beep onset. Each video onset is
    paired with the nearest beep within +-0.5 s. offset = audio - video (>0: audio lags)."""
    on = flash > FLASH_ON
    order = np.argsort(pts, kind='stable')
    v_on = []
    prev = False
    for i in order:
        if on[i] and not prev:
            v_on.append((float(pts[i]), int(codes[i])))
        prev = on[i]
    a_on = beep_onsets(aud, t0)
    res = []
    unmatched = 0
    for tv, c in v_on:
        if len(a_on) == 0:
            unmatched += 1
            continue
        j = int(np.argmin(np.abs(a_on - tv)))
        if abs(a_on[j] - tv) <= AV_PAIR_WINDOW:
            res.append((tv, c, float(a_on[j] - tv)))
        else:
            unmatched += 1
    if not res:
        return {"pass": False, "value": None,
                "detail": f"no sync markers measured ({len(v_on)} flashes, {len(a_on)} beeps)"}
    off = np.array([r[2] for r in res])
    lag, lead = float(off.max()), float(-off.min())
    bad = [(round(r[0], 3), round(r[2] * 1000, 1)) for r in res if r[2] > AV_MAX_LAG or -r[2] > AV_MAX_LEAD]
    ok = (lag <= AV_MAX_LAG) and (lead <= AV_MAX_LEAD) and len(res) >= AV_MIN_MARKERS
    # value: the offset (ms) with the largest violation ratio, signed (+ = audio late)
    worst = off[np.argmax(np.maximum(off / AV_MAX_LAG, -off / AV_MAX_LEAD))]
    return {"pass": bool(ok), "value": r3(worst * 1000),
            "detail": f"{len(res)} markers measured ({len(v_on)} flashes, {len(a_on)} beeps, {unmatched} unpaired); "
                      f"audio-minus-video offset ms: min {off.min()*1000:.1f}, median {np.median(off)*1000:.1f}, "
                      f"max {off.max()*1000:.1f}; allowed lead <= 45, lag <= 125; need >= {AV_MIN_MARKERS} markers; "
                      f"violations (video t, ms): {bad[:10]}"}


def check_audio_gap(aud, t0, a_ok, span):
    """M6. RMS in 10 ms windows; < -50 dBFS = silent. The evaluated span is the whole call
    (union of video and audio spans), so missing audio at start/end or in pts holes is silence."""
    s0, s1 = span
    i0 = int(round((s0 - t0) * SR))
    n = int(round((s1 - s0) * SR))
    buf = np.zeros(n, np.float32)
    a, b = max(0, i0), min(len(aud), i0 + n)
    if b > a:
        buf[a - i0:b - i0] = aud[a:b]
    w = int(SIL_WIN_S * SR)
    nw = len(buf) // w
    rms = np.sqrt(np.mean(buf[:nw * w].astype(np.float64).reshape(nw, w) ** 2, 1))
    db = 20 * np.log10(rms + 1e-12)
    sil = db < SILENCE_DBFS
    worst, at = 0.0, None
    for s, e in runs(sil):
        d = (e - s) * SIL_WIN_S
        if d > worst:
            worst, at = d, s0 + s * SIL_WIN_S
    note = "" if a_ok else " (audio pts mapping unavailable: contiguous timeline assumed)"
    return {"pass": bool(worst < SILENCE_MAX_S), "value": r3(worst),
            "detail": f"longest silence (<-50 dBFS, 10 ms RMS) {worst*1000:.0f} ms"
                      + (f" at t={at:.3f}s" if at is not None else "")
                      + f"; median level {np.median(db):.1f} dBFS; limit < {SILENCE_MAX_S*1000:.0f} ms" + note}


def check_continuity(codes):
    """M7. A source frame counts as delivered if at least one received frame shows it with a
    readable barcode (corrupt/concealed frames don't count)."""
    seen = np.zeros(N_SRC, bool)
    seen[codes[codes >= 0]] = True
    miss = np.flatnonzero(~seen)
    frac = len(miss) / N_SRC
    return {"pass": bool(frac <= MAX_MISSING_FRAC), "value": r3(frac * 100),
            "detail": f"{len(miss)}/{N_SRC} source frames missing or undecodable ({frac*100:.2f}%, limit 1%); "
                      f"first missing: {miss[:20].tolist()}"}


def check_latency(path, pts, codes, send_log, arrivals):
    """M8. (`codes`: barcode, or for unreadable frames the SSIM-best reference index.) For every video access unit in the TS, ffprobe gives its pts and the byte position
    where its PES starts. pts -> decoded frame -> barcode -> source frame n. The datagram carrying
    that byte is the last one whose byte_offset <= pos. latency = arrival - handoff(n)."""
    handoff = {}
    with open(send_log) as f:
        for r in csv.DictReader(f):
            handoff[int(r['frame'])] = float(r['handoff_wallclock'])
    offs, arr = [], []
    with open(arrivals) as f:
        for r in csv.DictReader(f):
            offs.append(int(r['byte_offset']))
            arr.append(float(r['arrival_wallclock']))
    o = np.argsort(offs, kind='stable')
    offs = np.array(offs)[o]
    arr = np.array(arr)[o]
    pr = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                         'packet=pts_time,pos', '-of', 'compact=p=0', path], capture_output=True, text=True)
    # packet pts -> nearest decoded frame pts (within 2 ms) -> source frame number
    fo = np.argsort(pts)
    fpts, fcode = pts[fo], codes[fo]
    lat = {}
    for line in pr.stdout.splitlines():
        d = dict(kv.split('=', 1) for kv in line.strip().split('|') if '=' in kv)
        try:
            t, pos = float(d['pts_time']), int(d['pos'])
        except (KeyError, ValueError):
            continue
        j = int(np.searchsorted(fpts, t))
        cand = [c for c in (j - 1, j) if 0 <= c < len(fpts)]
        if not cand:
            continue
        j = min(cand, key=lambda c: abs(fpts[c] - t))
        if abs(fpts[j] - t) > 0.002:
            continue
        n = int(fcode[j])
        if n not in handoff:
            continue
        k = int(np.searchsorted(offs, pos, side='right')) - 1
        if k < 0:
            continue
        l = arr[k] - handoff[n]
        if n not in lat or l < lat[n]:       # first delivery of a frame counts
            lat[n] = l
    if not lat:
        return {"pass": False, "value": None, "detail": "could not map any frame to a datagram"}
    ns = np.array(sorted(lat))
    ls = np.array([lat[n] for n in ns])
    p95 = float(np.percentile(ls, 95))
    first = ls[ns < 10 * FPS]
    last = ls[ns >= N_SRC - 10 * FPS]
    growth = float(np.median(last) - np.median(first)) if len(first) and len(last) else float('nan')
    ok = p95 <= LAT_P95_MAX and np.isfinite(growth) and growth <= LAT_GROWTH_MAX
    return {"pass": bool(ok), "value": r3(p95 * 1000),
            "detail": f"{len(ls)} frames mapped; latency ms: median {np.median(ls)*1000:.1f}, p95 {p95*1000:.1f} "
                      f"(limit 150), max {ls.max()*1000:.1f}; median last 10 s - first 10 s = "
                      f"{growth*1000:.1f} ms (limit 50)"}


# ============================================================================ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--capture', required=True)
    ap.add_argument('--ref', required=True)
    ap.add_argument('--send-log')
    ap.add_argument('--arrivals')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()

    checks = {}
    frames, pts = decode_video(a.capture)
    if len(frames) == 0:
        for k in ['freeze', 'black', 'frame_rate', 'quality', 'av_sync', 'continuity']:
            checks[k] = {"pass": False, "value": None, "detail": "no decodable video"}
        frames = np.zeros((0, H, W), np.uint8)
    else:
        # presentation order (B-frames are already reordered by the decoder; be safe anyway)
        o = np.argsort(pts, kind='stable')
        frames, pts = frames[o], pts[o]
        fdur = float(np.median(np.diff(pts))) if len(pts) > 1 else 1 / FPS
        t_start, t_end = float(pts[0]), float(pts[-1] + fdur)

        codes = read_barcodes(frames, pts)
        mean, p95, blocks, flash = picture_stats(frames)

        checks['freeze'] = check_freeze(pts, t_end, codes, blocks)
        checks['black'] = check_black(pts, t_end, mean, p95)
        checks['frame_rate'] = check_frame_rate(pts, t_start, t_end, codes)
        ref, _ = decode_video(a.ref)
        ssim, target = compute_ssim(frames, pts, codes, ref)
        del ref
        checks['quality'] = check_quality(pts, t_start, t_end, ssim)

    aud, at0, a_ok = decode_audio(a.capture)
    if len(frames):
        checks['av_sync'] = check_av_sync(pts, codes, flash, aud, at0)
    if len(aud):
        a_end = at0 + len(aud) / SR
        span = (min(at0, t_start) if len(frames) else at0, max(a_end, t_end) if len(frames) else a_end)
        checks['audio_gap'] = check_audio_gap(aud, at0, a_ok, span)
        if 'av_sync' not in checks:
            checks['av_sync'] = {"pass": False, "value": None, "detail": "no video"}
    else:
        checks['audio_gap'] = {"pass": False, "value": None, "detail": "no decodable audio"}
        checks['av_sync'] = {"pass": False, "value": None, "detail": "no decodable audio"}
    if len(frames):
        checks['continuity'] = check_continuity(codes)

    if a.send_log and a.arrivals:
        if len(frames):
            checks['latency'] = check_latency(a.capture, pts, target, a.send_log, a.arrivals)
        else:
            checks['latency'] = {"pass": False, "value": None, "detail": "no decodable video"}
    else:
        checks['latency'] = {"pass": None, "detail": "not a live run"}

    order = ['freeze', 'black', 'frame_rate', 'quality', 'av_sync', 'audio_gap', 'continuity', 'latency']
    checks = {k: checks[k] for k in order}
    overall = all(c['pass'] is not False for c in checks.values())
    with open(a.out, 'w') as f:
        json.dump({"pass": bool(overall), "checks": checks}, f, indent=2)
    for k in order:
        c = checks[k]
        print(f"{k:11s} {('PASS' if c['pass'] else 'SKIP' if c['pass'] is None else 'FAIL')}  {c.get('value')}  {c['detail']}")
    print("OVERALL", "PASS" if overall else "FAIL")
    sys.exit(0 if overall else 1)


if __name__ == '__main__':
    main()
