# FS-Bench v0.1: checker mutation test, manual triage (2026-12-20)

`analyze_bench.py` made 177 single-edit mutants of the 12 reference solutions. The checkers rejected 146 (82.5%). We read each of the 31 survivors by hand.

**Equivalent (19):** no change to any result the task spec cares about.
- Rounding precision changed (`round(x, 2)` → `round(x, 3)` and similar): WebRTC loss/jitter ×3, RTSP reconnect ×1, A/V sync ×1.
- `split(sep, 1)` → `split(sep, 2)` on lines that never contain a second separator: SDP codecs ×1, HLS playlist check ×4, ONVIF ×1 (`rsplit`).
- FFmpeg keyframe fix: loop start index 0 → 1 (argv[0] is always `ffmpeg`), and three variants of the `i + 1 < len(out)` guard that cannot fire because the output path is always last.
- RTP sequence loss: heuristic thresholds moved by one (`3000`, `< 3000`, `65536 - 100`, `> 65536 - 100`).

**Real gaps (12) and fixes for v0.2:**

| Task | Surviving mutation | Gap | Fix |
|---|---|---|---|
| WebRTC loss, jitter | `total > 0` → `total > 1` | No case with exactly one expected packet | Add a 1-packet interval |
| WebRTC loss, jitter | `jitter * 1000` → `* 1001` | Output rounded to 0.1 ms plus ±0.05 ms tolerance hides a 0.1% unit error at 12.3 ms | Add a case with jitter of 2 s or more |
| FFmpeg keyframe fix | `i += 2` → `i += 3` | No two target options adjacent in the input | Input with `-g 60 -keyint_min 30` side by side |
| ONVIF motion event | default `motion = False` → `True` | No message without a motion item | Add an event with no IsMotion/State item |
| ONVIF motion event | `and` → `or` in the item-name filter | No unrelated SimpleItem before the motion item | Add a SimpleItem with another name |
| Archive rotation | `total <= quota` → `<` | No case where usage equals the quota exactly | Add an exact-quota case |
| RTP sequence loss | `% 65536` → `% 65537` (×2) | Late packets across the wrap not covered | Reordered packet just before and after the wrap |
| RTP sequence loss | `s > max_seq` → `>=` | Duplicate of the current max near the wrap | Duplicate highest packet at 65535 |
| RTP sequence loss | `cycles + s` → `cycles - s` | Old-packet branch never reached | A packet older than the 3000 window |
| A/V sync offset | `>= 2**31` → `> 2**31` | Exact half-range timestamp difference | Difference of exactly 2^31 |
| A/V sync offset | `* 1000` → `* 1001` | Largest case is 50 ms: -50.05 rounds to -50.0, same as correct code; a 0.1% error only shows above ~100 ms | Add a 2,000 ms offset (error 2 ms) |

Against the 158 mutants that change behaviour, the checkers caught 92.4%.
