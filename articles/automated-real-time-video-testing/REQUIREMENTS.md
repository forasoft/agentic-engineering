# Media content checks for a video-call build (spec for the detector suite)

You are writing `detect.py`: an automated test that inspects what a receiver actually got
in a video call and fails the build when the media is broken. A "button works" E2E test
already exists; this one checks the CONTENT of video and audio.

## The test source (what the sender plays)
`ref.mkv` - 40 s, 640x360, 30 fps (1200 frames), H.264 near-lossless + 48 kHz mono PCM.
- Frame-number barcode, top strip (rows 0-31 are a dark band): starting at x=8, three guard
  blocks 12 px wide each (black, white, black), then 24 bits MSB first, each bit a 24-px-wide
  block, rows 4..27; white = 1, black = 0. Value = source frame number n (0..1199).
- Flash: a 60x60 square at x 570..629, y 290..349 is white on frames where n % 30 is 0, 1 or 2,
  dark otherwise. Frame n is meant to be shown at t = n/30 s.
- Audio: continuous 300 Hz tone at -30 dBFS (never silent), plus a 1 kHz beep at -6 dBFS,
  50 ms long, starting exactly at every whole second (t = 0, 1, 2 ... 39 s).
  So the flash onset of frame 30k and the beep onset at k s are a sync marker pair.
- The rest of the picture is moving texture and a moving red box; it is never static.

## What you get for a run under test
- File-path runs: `--capture capture.mkv` (H.264 + Opus as received and recorded).
- Live runs over the network additionally: `--send-log send_log.csv`
  (frame,handoff_wallclock: when frame n was handed to the sender's encoder) and
  `--arrivals capture_arrivals.csv` (byte_offset,arrival_wallclock: for every UDP datagram,
  where its bytes start in capture.ts and when it arrived at the receiver). Capture is MPEG-TS.
- Always `--ref ref.mkv`.

## Requirements (each one is a separate check in the output)
- M1 freeze: the received picture must not be frozen (showing no new content) for 500 ms or longer.
- M2 black: no interval of 200 ms or longer where the picture is black or nearly black.
- M3 frame_rate: in every 1-second window, at least 25 distinct source frames must be shown.
- M4 quality: compared with the reference frame it shows, picture quality must not drop.
  Use SSIM on luma; the 1-second mean must stay >= 0.50 and must never be more than 0.20
  below the median SSIM of the same run.
- M5 av_sync: at every sync marker, audio may lead video by at most 45 ms and lag it by at most
  125 ms (ITU-R BT.1359-1 detectability thresholds).
- M6 audio_gap: the received audio must never be silent (below -50 dBFS) for 200 ms or longer.
- M7 continuity: at most 1% of the 1200 source frames may be missing or undecodable.
- M8 latency (live runs only): transport latency of a frame = arrival of the datagram carrying
  the start of that frame minus its handoff time. p95 must be <= 150 ms, and the median over the
  last 10 s of frames minus the median over the first 10 s must be <= 50 ms (no growing queue).

## Contract
`python3 detect.py --capture C --ref R [--send-log S --arrivals A] --out result.json`
Writes JSON: {"pass": bool, "checks": {"freeze": {"pass": bool, "value": ..., "detail": "..."}, ...}}
with all eight keys (latency: {"pass": null, "detail": "not a live run"} when logs are absent).
Exit code 0 when everything passes, 1 otherwise. Python 3 + numpy + ffmpeg/ffprobe 6.1 only.
Must finish in under 2 minutes per run on 2 vCPU.
