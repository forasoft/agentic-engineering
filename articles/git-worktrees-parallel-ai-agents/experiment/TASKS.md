# Feature: playlist checks for hlskit (8 subtasks)

All code is Python 3 stdlib only. Every task adds: one module, its unit tests in tests/test_<module>.py,
one CLI command, and one changelog entry. Use the fixtures in tests/fixtures/ or create new ones
named tests/fixtures/<task-id>_*.m3u8. Run `python -m pytest -q` before you commit; all tests must pass.

T1 target-duration check
  hlskit/targetdur.py: check_target_duration(pl) -> list[int]
  Indices of segments whose duration, rounded to the nearest integer, exceeds pl.target_duration
  (RFC 8216 4.3.3.1). CLI command `check-target`: prints the offending indices, exit 1 if any, else 0.

T2 total duration
  hlskit/duration.py: total_duration(pl) -> float  (sum of segment durations, rounded to 3 decimals)
  CLI command `duration`: prints the value.

T3 irregular segments
  hlskit/irregular.py: irregular_segments(pl, tolerance=0.1) -> list[int]
  Indices of segments, excluding the last one, whose duration differs from pl.target_duration by more
  than tolerance * target_duration (a sign of keyframe interval != segment duration).
  CLI command `irregular`.

T4 master playlist parser
  hlskit/master.py:
    @dataclass Variant: bandwidth: int, resolution: str | None, codecs: str | None, uri: str
    parse_master_playlist(text: str) -> list[Variant]
  Must handle quoted attribute values that contain commas (CODECS="avc1.4d401e,mp4a.40.2").
  CLI command `variants`: one line per variant "bandwidth resolution uri".

T5 ABR ladder spacing   (depends on T4: code against the Variant / parse_master_playlist contract above;
                         if hlskit/master.py does not exist in your worktree, do NOT create it — import it
                         anyway and test with a small local stand-in object that has a .bandwidth attribute)
  hlskit/ladder.py: ladder_gaps(variants, min_ratio=1.3, max_ratio=2.0) -> list[tuple[int, int, float]]
  Sort variants by bandwidth; for each adjacent pair return (low_bw, high_bw, ratio) where
  ratio = high/low is < min_ratio or > max_ratio. CLI command `ladder` (reads a master playlist).

T6 live window
  hlskit/livewindow.py: live_window(pl) -> float | None  (None when pl.endlist; else total duration)
                        is_safe_window(pl) -> bool        (window >= 3 * target_duration; True for VOD)
  CLI command `live-window`.

T7 resolve URIs
  hlskit/resolve.py: resolve_uris(pl, base_url: str) -> list[str]  (urllib.parse.urljoin)
  CLI command `resolve` that takes an extra required option --base URL.

T8 JSON export
  hlskit/tojson.py: to_json(pl) -> str  (keys: version, target_duration, media_sequence, endlist,
  total_duration, segments: [{duration, uri}]; sort_keys=True, indent=2)
  CLI command `json`.
