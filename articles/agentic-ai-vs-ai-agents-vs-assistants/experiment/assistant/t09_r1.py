from datetime import datetime


def _parse_start(value: str) -> datetime:
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)


def files_to_delete(files: list, quota_bytes: int, keep_per_camera: int) -> list:
    total = sum(f["size"] for f in files)
    if total <= quota_bytes:
        return []

    order = sorted(
        range(len(files)),
        key=lambda i: (_parse_start(files[i]["start"]), i),
    )

    remaining = {}
    for f in files:
        remaining[f["camera"]] = remaining.get(f["camera"], 0) + 1

    deleted = []
    for i in order:
        if total <= quota_bytes:
            break
        f = files[i]
        cam = f["camera"]
        if remaining[cam] - 1 < keep_per_camera:
            continue
        remaining[cam] -= 1
        total -= f["size"]
        deleted.append(f["path"])

    return deleted
