# Agentic AI vs AI Agents vs AI Assistants: who holds the loop

Material for the Fora Soft article [Agentic AI vs AI Agents vs AI Assistants](https://www.forasoft.com/blog/article/agentic-ai-vs-ai-agents-vs-assistants).

**Checked:** 2026-12-19. Models change every few weeks; the model named below is an example as of that date, not a recommendation.

## What's here

| Path | What it is |
|---|---|
| `agent_loop.py` | A minimal agentic loop (perceive, plan, act, observe) in about 25 lines of Python, with a step cap. `python3 agent_loop.py` runs an offline demo with a scripted fake model. Swap `fake_llm` for your provider's tool-calling API. |
| `experiment/` | The assistant-vs-agent experiment: prompts, every solution, the agents' own tests, tool-call logs, token and time usage, and a script that re-checks everything. |

## The experiment (2026-12-19)

**Question.** On the same engineering task, what does handing the loop to the model change: pass rate, cost, time, behavior?

**Tasks.** Four FS-Bench v0.1 tasks from this repository (`../../fs-bench`): `t05_hls_media_validate`, `t09_archive_rotation`, `t10_rtp_sequence_loss`, `t12_fix_segment_lookup`. Two runs per task per mode, 16 runs in all.

**Model.** Claude Haiku tier, run as Claude Code subagents in a cloud Linux sandbox, one fresh subagent per run, no shared memory.

**Two modes.**

- **Assistant (a person holds the loop).** One call, no tools. Prompt: "Do not use any tools. Answer from your own knowledge in a single reply. Reply with exactly one Python code block that defines the requested function and any helpers it needs. Standard library only. No tests, no explanation." followed by the task text. Output saved in `experiment/assistant/`.
- **Agent (the model holds the loop).** The agent got a working directory with `TASK.md` and was told to write `solution.py`, write its own tests from the spec, run them and fix until confident, using only the shell, with every command going through `experiment/act.py`, a wrapper that logs each call (`log.jsonl`). It never saw the FS-Bench checker. Outputs in `experiment/agent/<task>_r<n>/`.

**Judge.** FS-Bench's own checkers, written by people before the experiment. Neither mode saw them.

**Re-run the grading** from the repository root:

```bash
python3 articles/agentic-ai-vs-ai-agents-vs-assistants/experiment/regrade.py
```

### Results

| | Assistant | Agent |
|---|---|---|
| Runs passing the hidden checker | 8 / 8 | 8 / 8 |
| Mean tokens per run (harness report) | 55,773 | 65,707 (+17.8%) |
| Median wall time per run | 14.4 s | 21.0 s |
| Total wall time, 8 runs | 124.7 s | 228.9 s (1.84x) |
| Tool calls | 0 | 33 reported by the harness, 31 logged by the wrapper |

- **No accuracy gain on these tasks.** Both modes passed everything. The tasks have precise specs; the loop had nothing to fix.
- **Every agent's first `solution.py` was its final one.** Across 8 agent runs, 8 of 31 logged commands failed. 2 were the agent's own tooling (running tests with `python3 -I`, which cannot import local files); the rest were failures of tests the agent wrote itself, which it fixed by correcting the tests. None led to a change in the solution.
- **2 of 8 agents called a tool they had been told not to use** (a no-argument scheduling call that was rejected, and an artifact lookup that returned "not found"). Both harmless here; both are why permissions belong in the harness, not in the prompt. One agent also wrote scratch files to `/tmp`, outside its directory.
- **Harness hiccup.** In assistant mode, 5 of 8 subagents ended without handing back their answer and returned the unchanged code block after a one-line nudge. Token and time figures are for the first call only.

- **The demo's own lesson.** The first version of `demo()` reported a correct fix as a failure: Python reused a stale bytecode cache because the fixed `calc.py` had the same size and modification second as the broken one. The demo now runs Python with `-B`. An agent reading that output would have chased a bug that didn't exist.

### Limits

Small, well-specified tasks; one model tier; two runs per cell. Token counts include roughly 54K tokens of fixed subagent context per run, so the relative difference matters more than the absolute numbers. This experiment shows the mechanics and the cost of the loop, not that agents never help: on tasks without a precise spec, or where the agent must explore an unfamiliar codebase, the loop is the point.

### One run, step by step (`t10_rtp_sequence_loss_r1`)

| # | Time | Loop phase | What happened |
|---|---|---|---|
| 1 | 0.0 s | Perceive | `cat TASK.md` |
| 2 | 33.2 s | Plan, act, observe | Wrote `solution.py` and 18 tests, ran them: one failed (exit 1) |
| 3 | 42.6 s | Act, observe | Wrote a randomized cross-check in `/tmp`: case 84 expected 24 lost packets, got 25 |
| 4 | 49.0 s | Act, observe | Narrowed it to one packet in the stream |
| 5 | 58.8 s | Act, observe | Concluded the test's expected value was wrong, rewrote `test_solution.py` |
| 6 | 61.6 s | Act, observe, stop | Fixed one more test; 18 of 18 pass. Declared done |

`solution.py` was never edited after step 2. The FS-Bench checker later confirmed it was correct.

## License

MIT, like the rest of the repository.
