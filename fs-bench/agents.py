#!/usr/bin/env python3
"""FS-Bench for coding agents: the same 12 tasks through Claude Code, Codex and Cursor in headless mode.

  python3 agents.py --agents claude,codex,cursor --runs 3
  python3 agents.py --agents claude --tasks t06_ffmpeg_hls_gop --runs 1      # quick check

For every task and run the agent gets a fresh empty folder and the task prompt, writes solution.py there
(it may run and test its own code), and the hidden FS-Bench checker grades the file. The checker is never
copied into the folder. Records pass/fail, wall time, turns, tokens and cost when the agent reports them.
Writes results/agents-<timestamp>/raw.jsonl; resume with --out-dir. Standard library only.

Agents use your own logins and subscriptions (claude, codex, cursor-agent CLIs must be installed and signed in).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

import fsbench_lib as L

PROMPT_TAIL = ("\n\nWrite your solution to a file named solution.py in the current directory. "
               "It must define the function described above. Standard library only. "
               "You may run and test your code. Do not ask questions; finish when solution.py is ready.")


def agent_cmd(agent, prompt):
    if agent == "claude":
        return ["claude", "-p", prompt, "--output-format", "json", "--permission-mode", "acceptEdits",
                "--allowedTools", "Read,Write,Edit,Bash"]
    if agent == "codex":
        return ["codex", "exec", "--json", "--skip-git-repo-check", "--sandbox", "workspace-write", prompt]
    if agent == "cursor":
        return ["cursor-agent", "-p", prompt, "--output-format", "json", "--force"]
    raise ValueError(agent)


BINARIES = {"claude": "claude", "codex": "codex", "cursor": "cursor-agent"}


def version(agent):
    try:
        return subprocess.run([BINARIES[agent], "--version"], capture_output=True, text=True, timeout=30).stdout.strip()[:80]
    except Exception:
        return None


def parse_usage(agent, stdout):
    """Best-effort token/cost extraction; formats differ by agent and version."""
    info = {}
    if agent in ("claude", "cursor"):
        for line in reversed(stdout.strip().splitlines()):
            try:
                j = json.loads(line)
            except ValueError:
                continue
            if isinstance(j, dict):
                u = j.get("usage") or {}
                info.update({"input_tokens": (u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0)
                             + (u.get("cache_creation_input_tokens") or 0) or None,
                             "output_tokens": u.get("output_tokens"), "cost_usd": j.get("total_cost_usd"),
                             "turns": j.get("num_turns"), "agent_error": j.get("is_error"),
                             "model": next(iter((j.get("modelUsage") or {}).keys()), j.get("model"))})
                break
    elif agent == "codex":
        inp = out = 0
        for line in stdout.splitlines():
            try:
                j = json.loads(line)
            except ValueError:
                continue
            u = j.get("usage") or (j.get("msg") or {}).get("info", {}).get("total_token_usage") if isinstance(j, dict) else None
            if isinstance(u, dict):
                inp = max(inp, u.get("input_tokens") or 0)
                out = max(out, u.get("output_tokens") or 0)
        info.update({"input_tokens": inp or None, "output_tokens": out or None})
    return info


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--agents", default="claude,codex,cursor")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--tasks", default="")
    ap.add_argument("--timeout", type=int, default=900, help="seconds per agent session")
    ap.add_argument("--out-dir", default=None)
    args = ap.parse_args()

    agents = [a for a in args.agents.split(",") if a]
    missing = [a for a in agents if not shutil.which(BINARIES[a])]
    if missing:
        print("not installed or not on PATH, skipping:", ", ".join(BINARIES[a] for a in missing))
        agents = [a for a in agents if a not in missing]
    if not agents:
        sys.exit("no agents to run")

    sel = set(t for t in args.tasks.split(",") if t)
    tasks = []
    for d in sorted(os.listdir(os.path.join(L.HERE, "tasks"))):
        p = os.path.join(L.HERE, "tasks", d, "task.json")
        if os.path.exists(p) and (not sel or d in sel):
            with open(p) as f:
                t = json.load(f)
            t["dir"] = os.path.join(L.HERE, "tasks", d)
            tasks.append(t)

    out_dir = args.out_dir or os.path.join(L.HERE, "results", "agents-" + time.strftime("%Y%m%d-%H%M"))
    os.makedirs(out_dir, exist_ok=True)
    raw = os.path.join(out_dir, "raw.jsonl")
    done = set()
    if os.path.exists(raw):
        for line in open(raw):
            r = json.loads(line)
            done.add((r["agent"], r["item"], r["run"]))
    env = L.environment("", "agents")
    env.update({"agents": {a: version(a) for a in agents}, "runs": args.runs})
    json.dump(env, open(os.path.join(out_dir, "env.json"), "w"), indent=2)
    print("agents:", env["agents"], "| tasks:", len(tasks), "| runs:", args.runs, "->", out_dir)

    with open(raw, "a") as out:
        for run in range(1, args.runs + 1):
            for t in tasks:
                for a in agents:
                    if (a, t["id"], run) in done:
                        continue
                    work = tempfile.mkdtemp(prefix="fsb-%s-" % a)
                    rec = {"agent": a, "item": t["id"], "category": t["category"], "run": run, "error": None}
                    t0 = time.time()
                    try:
                        p = subprocess.run(agent_cmd(a, t["prompt"] + PROMPT_TAIL), cwd=work, capture_output=True,
                                           text=True, timeout=args.timeout, stdin=subprocess.DEVNULL)
                        rec["exit_code"] = p.returncode
                        rec.update(parse_usage(a, p.stdout))
                        if p.returncode != 0:
                            rec["stderr_tail"] = (p.stderr or "")[-300:]
                    except subprocess.TimeoutExpired:
                        rec["error"] = "timeout after %ss" % args.timeout
                    rec["wall_s"] = round(time.time() - t0, 1)
                    sol = os.path.join(work, "solution.py")
                    if os.path.exists(sol):
                        code = open(sol).read()
                        rec["pass"], rec["reason"] = L.run_checker(t["dir"], code)
                        rec["code_chars"] = len(code)
                    else:
                        rec["pass"], rec["reason"] = False, "no solution.py"
                    shutil.rmtree(work, ignore_errors=True)
                    out.write(json.dumps(rec) + "\n")
                    out.flush()
                    print("  %-7s run %d %-30s %s %6.0fs" % (a, run, t["id"], "PASS" if rec["pass"] else "fail", rec["wall_s"]))

    # summary
    rows = [json.loads(l) for l in open(raw)]
    print("\n%-8s %8s %10s %10s %12s" % ("agent", "pass %", "median s", "runs", "cost $"))
    for a in sorted(set(r["agent"] for r in rows)):
        rs = [r for r in rows if r["agent"] == a]
        walls = sorted(r["wall_s"] for r in rs)
        cost = sum(r.get("cost_usd") or 0 for r in rs)
        print("%-8s %8.1f %10.0f %10d %12s" % (a, 100.0 * sum(r["pass"] for r in rs) / len(rs), walls[len(walls) // 2],
                                               len(rs), round(cost, 2) if cost else "n/a"))
    print("saved:", raw)


if __name__ == "__main__":
    main()
