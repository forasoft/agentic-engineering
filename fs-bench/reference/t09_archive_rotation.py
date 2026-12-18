def files_to_delete(files, quota_bytes, keep_per_camera):
    total = sum(f["size"] for f in files)
    if total <= quota_bytes:
        return []
    left = {}
    for f in files:
        left[f["camera"]] = left.get(f["camera"], 0) + 1
    out = []
    for f in sorted(files, key=lambda f: f["start"]):
        if total <= quota_bytes:
            break
        if left[f["camera"]] - 1 < keep_per_camera:
            continue
        left[f["camera"]] -= 1
        total -= f["size"]
        out.append(f["path"])
    return out
