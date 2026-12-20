# MK-104 · Frozen-video detection

Add `mediakit/freeze.py`:

- `detect_freezes(frames, min_freeze_us=None)` — `frames` is a list of `(rtp_ts, y_plane)` tuples for one video track, in order; `y_plane` is the raw luma plane as `bytes` (320×180 in production). Two consecutive frames are "the same" when the mean absolute difference of their luma bytes is ≤ 1.0.
- A freeze is a maximal run of frames i..j (j > i) where every frame in (i, j] is the same as its predecessor. Report each freeze whose duration (time of j − time of i) is at least `min_freeze_us` as `(start, duration)`, where start is measured from the first frame of the list. Default minimum is 500 ms.
- Empty input or frames of different sizes are invalid input.

Recordings run up to 2 hours at 30 fps, so keep it reasonably fast. Add unit tests.
