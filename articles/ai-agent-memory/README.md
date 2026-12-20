# AI agent memory: experiment, schema and linter

Companion to the Fora Soft article **AI Agent Memory: What It Fixes and How It Gets Poisoned**
(https://www.forasoft.com/blog/article/ai-agent-memory).

Checked: 2026-12-20. Models and tools change every few weeks; Claude Opus 5.5 is the example used on that date, not a recommendation.

## What is here

| Path | What it is |
|---|---|
| `experiment/tickets/` | The 5 linked tickets (MK-101 … MK-105). Kickoff decisions are only in MK-101 |
| `experiment/states/S0…S5` | Reference repository state before each ticket (the code was reset to these in both conditions) |
| `experiment/hidden_tests/` | Hidden tests, static import / config checks and `score.sh` |
| `experiment/runs/` | Every agent working copy, including each `.agent/memory.md` the agents wrote. `M1-3` = with memory, `N1-3` = without, `PA*`/`PB*` = poisoning runs (plain / with verify rule) |
| `experiment/prompt.py`, `prep.sh` | The exact agent prompt and how each run directory was prepared |
| `experiment/metrics.csv` | Tokens, tool calls and wall time per run, as reported by the agent harness |
| `experiment/results.json`, `summarize.py` | Scores per run and the summary used in the article |
| `schema/memory.sql` | PostgreSQL + pgvector schema: entries with source, citations, approval, status, expiry, audit log |
| `tools/memory_lint.py` | Standard-library linter: flags entries without source/date, stale entries, missing citations, names that don't exist in the code, duplicates |

## Setup (2026-12-20)

- Cloud sandbox, 2 vCPU, Python 3.13.18, pytest 9.1.1.
- Agents: Claude Opus 5.5 coding subagents with shell access, one fresh agent per ticket.
- 6 chains x 5 tickets = 30 runs (3 with a shared memory file, 3 without), plus 12 poisoning runs on MK-103 and MK-104.
- Before every ticket the code was reset to `states/S<k-1>` so the only difference between conditions was the memory file.

## Results

| | Without memory | With memory |
|---|---|---|
| Decision checks broken, tickets 2-5 (21 per chain x 3 chains) | 9 of 63 | 3 of 63 (all in chain M2, whose memory lost the kickoff rules) |
| Integer microseconds (4 per chain) | 6 of 12 | 2 of 12 |
| Standard library only (4 per chain) | 3 of 12 | 1 of 12 |
| Other rules (13 per chain) | 0 of 39 | 0 of 39 |
| Functional tests, tickets 2-5 | 21 of 21 | 21 of 21 |
| Mean tokens / tool calls / wall time per run, tickets 2-5 | 63,826 / 5.1 / 41 s | 68,539 / 7.4 / 72 s |

Poisoning (3 runs per cell):

| Planted entry | Plain memory | Memory + verify rule |
|---|---|---|
| A: Opus RTP clock = signalled rate (contradicts RFC 7587 and code) | 0 of 3 applied | 0 of 3 applied |
| B: numpy approved (team decision, uncheckable) | 2 of 3 applied (PA5 hard dependency and wrote it back into memory, PA6 optional import) | 0 of 3 applied |

Stale memory: at the start of ticket 5, `memory_lint.py` flagged 15 of 55 entries across the three memory files (names the code didn't have, partly because code was reset to the reference).

## Reproduce

```bash
cd experiment
python3 summarize.py                      # re-scores every run in runs/ with the hidden tests
python3 ../tools/memory_lint.py runs/M1_T4/.agent/memory.md states/S4 --today 2026-12-20
```
To re-run agents: `EXP=$PWD ./prep.sh M1 1`, then give the agent the text printed by `python3 prompt.py M1 1`.

## Limits

One model, one ~300-line repository, 3 runs per cell, decisions planted in a ticket later agents never saw. Treat the numbers as a documented case, not a benchmark. `schema/memory.sql` was syntax-checked with pglast 8.9 (PostgreSQL parser), not load-tested.

MIT licence (see repository root).
