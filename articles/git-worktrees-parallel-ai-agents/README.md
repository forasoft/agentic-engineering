# Git worktrees for parallel AI agents — experiment kit

Companion to the Fora Soft article **Git Worktrees for Parallel AI Agents**:
https://www.forasoft.com/blog/article/git-worktrees-parallel-ai-agents

Checked: 2026-12-19 · git 2.43.0 · Python 3.13 stdlib + pytest 9.1 · agents: Claude Opus 5.5 subagents (an example on that date; models change every few weeks) · host: Linux cloud sandbox, 2 vCPU.

## What's here

| Path | What it is |
|---|---|
| `scripts/agent-worktree.sh` | Create / remove / list one worktree per agent: branch `agent/<id>`, a free port block allocated under `flock`, `.env.agent` with ports and DB name, kept out of commits via `.git/info/exclude` |
| `scripts/conflict_matrix.py` | Counts conflicting branch pairs (`git merge-tree --write-tree`) and conflicted merges when branches are merged in order |
| `scripts/merge-queue-ci.yml` | Minimal GitHub Actions workflow that runs on both `pull_request` and `merge_group` |
| `experiment/TASKS.md` | The 8-task feature (HLS playlist checks) every setup built |
| `experiment/RULES_NAIVE.md`, `RULES_CONTRACT.md` | Registration rules: shared registry vs contract first |
| `experiment/prompt_tpl.txt`, `integrator_tpl.txt` | Prompts given to each coding agent and to the integrator agent |
| `fixtures/shared-registry/`, `fixtures/contract-first/` | Starting repositories (bytecode removed; the run fixture tracked `__pycache__` by mistake) |
| `results/summary.json` | Per-setup timings, conflicts and tokens |
| `results/integration_*.log` | Integrator's log per branch, incl. the lost `--base` change in the 8-agent run |
| `results/conflicts_*.json` | Pairwise and sequential conflict counts |
| `results/mechanics.md` | `git worktree add` vs `git clone --local` vs full copy on FFmpeg, 5 runs |

## Results (one run per setup)

| Setup | Agents' work | Integration | Total to green main | Conflicting pairs | Conflicted merges |
|---|---|---|---|---|---|
| 1 agent, 8 tasks | 85.3 s | 4.5 s | 89.8 s | – | 0 |
| 4 agents, 2 tasks each | 29.0 s | 40.8 s | 69.8 s | 6 of 6 | 3 |
| 8 agents, shared registry | 23.4 s | 69.8 s | 93.2 s | 28 of 28 | 7 |
| 8 agents, contract first | 21.9 s | 12.0 s | 33.9 s | 0 of 28 | 0 |

Caveats: n = 1 per setup; tiny tasks (41–114 added lines), so model latency dominates; R1 and R4 ran while the R8c integrator was running; token totals include ~60k fixed context per agent.

## Reproduce

```bash
git init demo && cd demo && cp -r ../fixtures/shared-registry/. . && git add -A && git commit -m base
for i in 1 2 3 4 5 6 7 8; do ../scripts/agent-worktree.sh add a$i; done
# give each agent experiment/TASKS.md + RULES_*.md and its worktree (prompt: experiment/prompt_tpl.txt)
python3 ../scripts/conflict_matrix.py . agent/a1 agent/a2 agent/a3 agent/a4 agent/a5 agent/a6 agent/a7 agent/a8
```

License: MIT (repository root).
