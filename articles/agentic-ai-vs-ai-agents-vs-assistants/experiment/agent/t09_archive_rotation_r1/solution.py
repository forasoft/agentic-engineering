from datetime import datetime


def _start_key(item):
    s = item["start"]
    # Same format and time zone for all entries, so parsing gives a total order.
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def files_to_delete(files: list, quota_bytes: int, keep_per_camera: int) -> list:
    total = sum(f["size"] for f in files)
    if total <= quota_bytes:
        return []

    remaining = {}
    for f in files:
        remaining[f["camera"]] = remaining.get(f["camera"], 0) + 1

    # Oldest first; ties broken by input order (sort is stable).
    order = sorted(files, key=_start_key)

    deleted = []
    for f in order:
        if total <= quota_bytes:
            break
        cam = f["camera"]
        if remaining[cam] - 1 < keep_per_camera:
            continue  # would leave this camera below its minimum; skip it
        deleted.append(f["path"])
        remaining[cam] -= 1
        total -= f["size"]
    return deleted
