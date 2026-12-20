# Automated video quality testing for real-time apps: frozen frames, A/V sync, latency

Companion code and raw results for the article
[Automated Video Quality Testing for Real-Time Apps](https://www.forasoft.com/blog/article/automated-real-time-video-testing) (Fora Soft, 2026-12-20).

**What this is.** A small, reproducible harness that checks the *content* of what a call receiver gets, not just that a
call connected. A 40-second test clip carries a frame-number barcode and flash/beep sync markers. We pass it through a
"system under test" with 10 injected defects (plus 6 clean or within-tolerance controls), and run detectors over the
received capture. Two independent coding agents wrote the detectors (`agents/A`, `agents/B`) from `REQUIREMENTS.md` and
two known-good captures only; they never saw the defect builds.

**Checked:** 2026-12-20 · ffmpeg/ffprobe 6.1.1 · Python 3.12 · numpy 2.x · Pillow · Linux sandbox with 2 vCPU.
Agents: Claude Opus 5.5 as coding subagents (an example on the date, not a recommendation; models change every few weeks).

## Layout
| Path | What |
|---|---|
| `harness/gen_source.py` | Builds `ref.mkv`: 640x360, 30 fps, 24-bit frame-number barcode, flash on frames n%30<3, 1 kHz beep each second over a 300 Hz bed |
| `harness/sut.py` | File-path system under test: decode, inject one defect profile, encode like a call (H.264 1.2 Mbit/s, Opus 48 kbit/s) |
| `harness/sender.py`, `relay.py`, `rx.py`, `run_live.sh` | Live path: real-time x264 zerolatency + Opus over MPEG-TS/UDP, a user-space netem-like relay (delay, FIFO jitter, ramp, loss), receiver that logs datagram arrival times |
| `harness/oracle.py` | Our reference measurements, used to confirm every defect is observable |
| `harness/naive_check.py` | The "button works" baseline: streams present, duration OK, decoder reports no errors |
| `harness/ffmpeg_filters.sh` | FFmpeg freezedetect / blackdetect / silencedetect with defaults vs spec thresholds |
| `REQUIREMENTS.md` | The spec the agents worked from (M1-M8) |
| `agents/A/detect.py`, `agents/B/detect.py` | Agent-written detectors, unedited |
| `results/raw/` | Every JSON verdict and run time; `results/summary.json` is the matrix |

## Run
```bash
bash harness/run_all.sh          # ~8 min: 9 file runs, 7 live runs (real time), both detectors, baselines
python3 harness/summarize.py     # prints the matrix
```

## Results (2026-12-20)
- Both agent-written detectors: 10 of 10 defects caught by the intended check, 0 false alarms on 6 controls.
- "Button works" baseline: 1 of 10 (only 3 % packet loss produced decoder errors).
- FFmpeg filters with default settings: 0 of 7 file-path defects; freezedetect at the default −60 dB noise floor missed a
  2-second freeze after H.264 re-encoding even at d=0.5; −40 dB caught it.
- Detector run time per 40-s capture: A 6.5-9.3 s, B 11.3-18.7 s.

Caveats: synthetic clip and a localhost network; latency is handoff-to-encoder to datagram arrival (no capture or
display delay); one defect per run. See the article for limits.

License: MIT (repository root).
