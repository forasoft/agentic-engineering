# Starting ladder for 16:9 H.264 VOD (30 fps)

| Rung | Resolution | Video bitrate | maxrate | bufsize |
|---|---|---|---|---|
| 1 | 1920x1080 | 5000k | 5350k | 7500k |
| 2 | 1280x720 | 2800k | 3000k | 4200k |
| 3 | 640x360 | 800k | 856k | 1200k |

maxrate = about 1.07 x target, bufsize = about 1.5 x target. Keep all rungs on the same keyframe grid:
`-g <fps x segment seconds>` (or a divisor of it) and `-sc_threshold 0`.
Use one audio sample rate (48 kHz) for every rendition.
These numbers are a starting point, not a per-title optimised ladder.
