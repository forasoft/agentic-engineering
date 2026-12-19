"""Pairwise and sequential conflict measurement for agent branches.
usage: python3 conflict_matrix.py <repo> <branch>...   (branches merged in the given order)"""
import itertools, json, re, subprocess, sys

repo, branches = sys.argv[1], sys.argv[2:]

def git(*a, check=False):
    return subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, check=check)

def merge_tree(a, b):
    r = git("merge-tree", "--write-tree", "--name-only", a, b)
    files = []
    if r.returncode == 1:
        # output: tree oid, conflicted file names, blank line, messages
        lines = r.stdout.splitlines()[1:]
        for ln in lines:
            if not ln.strip():
                break
            files.append(ln.strip())
    return r.returncode, sorted(set(files))

pairs = {}
for a, b in itertools.combinations(branches, 2):
    rc, files = merge_tree(a, b)
    pairs[f"{a}|{b}"] = files

# sequential: merge in order onto main with a throwaway tree, resolving nothing:
# count how many branches conflict with the integration result of the ones before it
# (conflicted merges are resolved by taking both sides — 'union' — just to keep going).
seq = []
cur = "main"
tmp = git("rev-parse", "main").stdout.strip()
for b in branches:
    rc, files = merge_tree(tmp, b)
    seq.append({"branch": b, "conflict_files": files})
    # build the next integration commit: union-resolve via a scratch worktree
    wt = f"/tmp/cm_{abs(hash(repo))}"
    subprocess.run(["rm", "-rf", wt])
    git("worktree", "add", "-q", "--detach", wt, tmp, check=True)
    m = subprocess.run(["git", "-C", wt, "-c", "user.name=i", "-c", "user.email=i@x", "merge", "-q", "--no-ff", "-m", f"merge {b}", b], capture_output=True, text=True)
    if m.returncode != 0:
        for f in files:
            p = f"{wt}/{f}"
            s = open(p).read()
            s = re.sub(r"<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n", lambda mm: mm.group(1) + mm.group(2), s, flags=re.S)
            open(p, "w").write(s)
            subprocess.run(["git", "-C", wt, "add", f])
        subprocess.run(["git", "-C", wt, "-c", "user.name=i", "-c", "user.email=i@x", "commit", "-q", "--no-edit"], capture_output=True)
    tmp = subprocess.run(["git", "-C", wt, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    git("worktree", "remove", "--force", wt)
n_pairs = len(pairs); n_conf = sum(1 for v in pairs.values() if v)
files_count = {}
for v in pairs.values():
    for f in v:
        files_count[f] = files_count.get(f, 0) + 1
print(json.dumps({"branches": len(branches), "pairs": n_pairs, "conflicting_pairs": n_conf,
                  "conflict_files_in_pairs": files_count,
                  "sequential_conflicted_merges": sum(1 for s in seq if s["conflict_files"]),
                  "sequential": seq}, indent=1))
