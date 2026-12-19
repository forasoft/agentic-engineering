A video management system stores recordings as files. Write a Python function `files_to_delete(files: list, quota_bytes: int, keep_per_camera: int) -> list` that decides which recordings to delete.

Each file is {"path": str, "camera": str, "start": ISO-8601 string, "size": int bytes}.

Rules:
- If the total size is already <= quota_bytes, delete nothing.
- Otherwise delete files from oldest to newest (by start time across all cameras) until the total is <= quota_bytes.
- Never delete a file if that would leave its camera with fewer than keep_per_camera files; skip it and continue with the next oldest file.
- If the quota cannot be reached under these rules, delete everything that is allowed.
- Return the deleted paths in deletion order.

Start times all use the same format and time zone. Standard library only.

Put your final function in solution.py in this directory (entrypoint: files_to_delete).
