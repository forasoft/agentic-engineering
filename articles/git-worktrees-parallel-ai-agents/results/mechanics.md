# Worktree vs clone on FFmpeg (2026-12-19)
Repo: https://github.com/FFmpeg/FFmpeg.git at 6dcf0b21bd (2026-12-19), 12,225 tracked files, .git = 545 MB, full checkout 671 MB.
Host: Linux cloud sandbox, 2 vCPU, git 2.43.0. 5 runs each; times are wall-clock seconds.

| Method | run1 | run2 | run3 | run4 | run5 | median | extra disk |
|---|---|---|---|---|---|---|---|
| git worktree add --detach | 0.58 | 0.59 | 0.57 | 0.59 | 0.63 | 0.59 | 126 MB (working files only; objects shared) |
| git clone --local (hardlinks) | 0.53 | 0.55 | 0.54 | 0.58 | 0.54 | 0.54 | 128 MB (objects hardlinked, same filesystem only) |
| git clone --no-local (full copy) | 49.0 | 48.8 | 48.5 | 50.1 | 54.6 | 49.0 | 668 MB |
| git clone from GitHub (network, 1 run) | 42.9 | | | | | | 671 MB |

Error messages observed (git 2.43.0):
- fatal: 'demo' is already used by worktree at '/tmp/mb/wtd'
- error: cannot delete branch 'demo' used by worktree at '/tmp/mb/wtd'
- fatal: '../wtd' contains modified or untracked files, use --force to delete it
- fatal: cannot remove a locked working tree, lock reason: agent a3 running
- git worktree prune -v: Removing worktrees/wt2: gitdir file points to non-existent location
