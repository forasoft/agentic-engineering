def pick_timestamps(duration_s: float, count: int = 3) -> list:
    """Evenly spaced thumbnail timestamps, skipping the first and last 5%."""
    if duration_s <= 0 or count <= 0:
        return []
    start, end = duration_s * 0.05, duration_s * 0.95
    step = (end - start) / count  # BUG: should be (count - 1) for count > 1
    return [round(start + i * step, 2) for i in range(count)]


def ffmpeg_cmd(src: str, t: float, out: str) -> list:
    return ["ffmpeg", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1", out]
