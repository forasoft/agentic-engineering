A video player seeks by finding which HLS segment contains a playback position. Users report that seeking sometimes lands one segment too late and that seeking to the very end crashes. Here is the current code:

```python
def segment_for_time(t, durations):
    acc = 0
    for i, d in enumerate(durations):
        acc += d
        if t <= acc:
            return i + 1
    return len(durations)
```

Spec: `durations` are segment lengths in seconds. Segment i covers the half-open interval [start_i, start_i + durations[i]). Return the index (0-based) of the segment containing t. Return None if t < 0 or t >= the total duration, or if durations is empty. Durations come from #EXTINF and have at most 3 decimal places. Compare positions at millisecond precision (round t and every duration to whole milliseconds first) so that floating-point accumulation never puts an exact boundary like 0.3 s into the previous segment.

Return the fixed `segment_for_time` function. Standard library only.

Put your final function in solution.py in this directory (entrypoint: segment_for_time).
