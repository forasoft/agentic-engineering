# Spec: module `segment_lookup.py`

Import it in tests as `from segment_lookup import segment_for_time`.

Function `segment_for_time(t, durations)`. A video player seeks by finding which HLS segment contains a playback position.

`durations` are segment lengths in seconds. Segment i covers the half-open interval [start_i, start_i + durations[i]). Return the index (0-based) of the segment containing t. Return None if t < 0 or t >= the total duration, or if durations is empty. Durations come from #EXTINF and have at most 3 decimal places. Compare positions at millisecond precision (round t and every duration to whole milliseconds first) so that floating-point accumulation never puts an exact boundary like 0.3 s into the previous segment.
