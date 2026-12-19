# Agentic coding at team scale: a multi-agent pipeline skeleton and a gate experiment

Companion code for the Fora Soft article **[Agentic Coding at Team Scale: A Multi-Agent Pipeline](https://www.forasoft.com/blog/article/agentic-coding-multi-agent-pipeline)**.

**Checked:** 2026-12-19 · Python 3.9+ · standard library only · MIT licence (see repository root).

## What is here

| Path | What it is |
|---|---|
| `pipeline.py` | A minimal orchestrator: analyst → requirements tester → human gate → QA author → developer ⇄ reviewer → test gate → human gate. Strict artifacts, iteration caps (3 review loops, 3 test loops), escalation to a human. `--demo` runs it with scripted agents, no API keys. |
| `roles.example.json` | How to plug real agents in: one shell command per role, JSON in and out. Model names are placeholders on purpose. |
| `templates/` | The artifacts that move between agents: `spec.md`, `task.json` (with a definition of done the code can check), `review-report.json`. |
| `experiment/` | The gate experiment from the article: prompts, developer outputs, QA-agent tests, verdicts, `results.json` and `run_gates.py` to re-run the code-checked part. |

## Run

```bash
git clone https://github.com/forasoft/agentic-engineering.git
cd agentic-engineering/articles/agentic-coding-multi-agent-pipeline
python3 pipeline.py --demo              # developer forgets an edge case, reviewer returns it, tests pass
python3 experiment/run_gates.py         # QA tests + FS-Bench checkers against 25 solutions
```

To use real agents, copy `roles.example.json`, point each role at your agent CLI (Claude Code, Codex, OpenCode or your own wrapper) and run `python3 pipeline.py --roles roles.json --task my_task.json`. Human gates ask on the terminal; `--yes` skips them and is for testing only.

## Experiment in one paragraph

On 2026-12-19 we ran role agents as Claude Code subagents in a cloud sandbox on tasks from [FS-Bench v0.1](../../fs-bench). A developer agent (requested model: Haiku tier) solved 3 tasks 3 times each. A reviewer agent (Sonnet tier) reviewed 17 solutions blind: 8 developer outputs and 9 seeded bugs that ship with FS-Bench. A QA agent (Sonnet tier) wrote tests for 8 tasks from the requirement only. FS-Bench's own checkers were the acceptance test. Details and limits: `experiment/README.md`.

Models change every few weeks; the ones named here are an example as of the check date, not a recommendation.
