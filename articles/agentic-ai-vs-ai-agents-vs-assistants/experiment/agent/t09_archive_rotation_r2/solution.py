from datetime import datetime


def _start_key(value):
    """Sort key for an ISO-8601 start time. Falls back to the raw string."""
    text = value
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return (0, datetime.fromisoformat(text).timestamp(), "")
    except (ValueError, OverflowError):
        return (1, 0.0, value)


def files_to_delete(files: list, quota_bytes: int, keep_per_camera: int) -> list:
    total = sum(f["size"] for f in files)
    if total <= quota_bytes:
        return []

    keep = max(0, keep_per_camera)
    remaining = {}
    for f in files:
        remaining[f["camera"]] = remaining.get(f["camera"], 0) + 1

    # Oldest first; equal start times keep their input order (stable sort).
    order = sorted(range(len(files)), key=lambda i: _start_key(files[i]["start"]))

    deleted = []
    for i in order:
        if total <= quota_bytes:
            break
        f = files[i]
        cam = f["camera"]
        if remaining[cam] - 1 < keep:
            continue  # would leave this camera under its minimum; keep it
        remaining[cam] -= 1
        total -= f["size"]
        deleted.append(f["path"])
    return deleted
