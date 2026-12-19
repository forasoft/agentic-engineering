from collections import Counter
from datetime import datetime


def _parse_start(value):
    s = value.strip()
    if s.endswith("Z") or s.endswith("z"):
        s = s[:-1] + "+00:00"
    return datetime.fromisoformat(s)


def files_to_delete(files: list, quota_bytes: int, keep_per_camera: int) -> list:
    total = sum(int(f["size"]) for f in files)
    if total <= quota_bytes:
        return []

    # Stable sort: files with identical start times keep their input order.
    ordered = sorted(files, key=lambda f: _parse_start(f["start"]))
    remaining = Counter(f["camera"] for f in files)

    deleted = []
    for f in ordered:
        if total <= quota_bytes:
            break
        camera = f["camera"]
        if remaining[camera] - 1 < keep_per_camera:
            continue
        remaining[camera] -= 1
        total -= int(f["size"])
        deleted.append(f["path"])

    return deleted
