# AI agent orchestration: Multica vs Paperclip vs LangGraph — experiment code

Companion to the Fora Soft article **AI Agent Orchestration: Multica vs Paperclip vs LangGraph**
(https://www.forasoft.com/blog/article/ai-agent-orchestration-multica-paperclip).

Checked: 2026-12-19. Next freshness check: by 2027-03-19 (versions, licenses, pricing change monthly).

## What is here

| File | What it is |
|---|---|
| `mini_orchestrator.py` | ~150-line orchestrator: queue, dependencies, priorities, atomic claim, budget reservation, audit log, plus the naive-vs-atomic experiment |
| `paperclip_probe.py` | Drives a local Paperclip through its REST API (no model): 8 agents race for 25 issues; agent budget hard stop |
| `results/mini_orchestrator_results.json` | Raw results, 5 seeds × 2 modes |
| `results/paperclip_probe_result.json` | Raw probe output (IDs are from a throwaway local instance) |
| `SETUP_NOTES.md` | Self-hosting notes for Paperclip and Multica as of 2026-12-19 |

## Experiment 1: naive queue vs atomic claims

200 tasks (30% depend on an earlier task, 3 priority levels), 8 concurrent workers, $150 budget, 5 seeds.
Agents are deterministic stubs (sleep 2–6 ms, cost = estimate × U(0.8, 1.6)), so the result measures the orchestrator, not a model.

| Metric (5 seeds) | Naive | Atomic |
|---|---|---|
| Duplicate runs | 48–60, mean 54.4 (41% of runs) | 0 |
| Distinct tasks run within $150 | 67–87, mean 79 | 120–126, mean 123.2 |
| Budget overrun | $4.15–6.22, mean $5.09 | $0 |

Limits: SQLite, one machine, a 1 ms gap between read and write in the naive mode (real heartbeats make the window wider), stub agents.

Run: `python3 mini_orchestrator.py` (Python 3.10+, standard library only).

## Experiment 2: Paperclip probe

Paperclip v2026.1214.0 (MIT), Node.js 24.24, external PostgreSQL 16, `local_trusted` mode, Linux container.

- 200 concurrent checkout calls (8 agents × 25 issues): 25 × HTTP 200, 175 × HTTP 409 — exactly one winner per issue.
- Agent budget $1.00, reported cost $1.20 → agent budget policy `hard_stop`.
- The cost event used a model name Paperclip had no price for; the default unpriced-usage policy `block` paused the whole company (company hard stop at 0.12% utilization). `heartbeat/invoke` then returned 409 "Company is not active".

Run: start Paperclip locally, then `python3 paperclip_probe.py`.

## License

MIT, like the rest of this repository.
