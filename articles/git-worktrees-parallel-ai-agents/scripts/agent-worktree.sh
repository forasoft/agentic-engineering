#!/usr/bin/env bash
# agent-worktree.sh — give one coding agent its own git worktree, branch, port block and .env.
# Usage:
#   agent-worktree.sh add <agent-id> [base-ref]   # create ../wt/<agent-id> on branch agent/<agent-id>
#   agent-worktree.sh rm  <agent-id>              # remove worktree (keeps the branch if unmerged)
#   agent-worktree.sh ls                          # list worktrees with their ports
# Env: WT_ROOT (default: <repo>/../wt), PORT_BASE (default 4100), PORT_STEP (default 10)
set -euo pipefail

repo_root=$(git rev-parse --show-toplevel)
wt_root=${WT_ROOT:-"$(dirname "$repo_root")/wt"}
port_base=${PORT_BASE:-4100}
port_step=${PORT_STEP:-10}
ports_file="$(git rev-parse --git-common-dir)/agent-ports"   # shared by all worktrees
touch "$ports_file"

cmd=${1:-}; id=${2:-}
case "$cmd" in
  add)
    [[ -n "$id" ]] || { echo "usage: $0 add <agent-id> [base-ref]" >&2; exit 2; }
    base=${3:-HEAD}
    dir="$wt_root/$id"; branch="agent/$id"
    [[ -e "$dir" ]] && { echo "worktree $dir already exists" >&2; exit 1; }
    # allocate the lowest free port block under a lock, so parallel calls don't collide
    exec 9>"$ports_file.lock"; flock 9
    slot=0; while grep -q " $slot\$" "$ports_file"; do slot=$((slot+1)); done
    echo "$id $slot" >> "$ports_file"
    flock -u 9
    port=$((port_base + slot*port_step))
    mkdir -p "$wt_root"
    git worktree add -q -b "$branch" "$dir" "$base"
    # per-agent environment: ports, database name, cache dirs never shared
    {
      echo "AGENT_ID=$id"
      echo "APP_PORT=$port"
      echo "DEBUG_PORT=$((port+1))"
      echo "DB_NAME=app_${id//[^a-zA-Z0-9]/_}"
      echo "TMPDIR=$dir/.tmp"
    } > "$dir/.env.agent"
    mkdir -p "$dir/.tmp"
    # keep local files out of commits without touching the shared .gitignore
    excl="$(git rev-parse --git-common-dir)/info/exclude"; mkdir -p "$(dirname "$excl")"; touch "$excl"
    for pat in .env.agent .tmp/; do grep -qxF "$pat" "$excl" || echo "$pat" >> "$excl"; done
    echo "$dir  branch=$branch  APP_PORT=$port"
    ;;
  rm)
    [[ -n "$id" ]] || { echo "usage: $0 rm <agent-id>" >&2; exit 2; }
    git worktree remove "$wt_root/$id"
    exec 9>"$ports_file.lock"; flock 9
    grep -v "^$id " "$ports_file" > "$ports_file.tmp" || true; mv "$ports_file.tmp" "$ports_file"
    git branch -d "agent/$id" 2>/dev/null || echo "branch agent/$id kept (not merged)"
    ;;
  ls)
    git worktree list
    echo "--- ports"; cat "$ports_file"
    ;;
  *) sed -n '2,7p' "$0"; exit 2 ;;
esac
