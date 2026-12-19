# Gate experiment (2026-12-19)

## Question
Do independent agent gates (a reviewer that reads code, a QA agent that writes tests without seeing code) catch defects a developer agent ships, and how often do they wrongly reject good code?

## Setup
- **Runner:** Claude Code subagents in a cloud Linux sandbox, one call per role per item, no shared memory between calls.
- **Models requested:** developer = Haiku tier; reviewer and QA author = Sonnet tier (Claude 5.5 family on 2026-12-19). An example on that date, not a recommendation.
- **Tasks:** FS-Bench v0.1. Developer runs: t04 (HLS master playlist), t10 (RTP loss across wraparound), t12 (fix an HLS seek bug), 3 runs each, prompt only, no tools.
- **Seeded bugs:** the 9 known-wrong solutions in `fs-bench/tests/wrong/` (7 tasks), written to look plausible.
- **Reviewer:** read only `task.txt` and `code.py`, could not run code, returned `{"verdict": "APPROVE"|"RETURN", "issues": [...]}`. 17 cases (8 developer outputs + 9 seeded bugs), shuffled, file names hidden.
- **QA author:** read only the requirement, wrote `run(f)` tests (9–13 cases each), never saw any solution. Files: `qa_tests/`.
- **Acceptance:** FS-Bench `check.py`, written before the experiment by people.

## Results
| Gate | Seeded bugs caught | Correct code rejected |
|---|---|---|
| Reviewer agent (reads code) | 9 / 9 | 0 / 8 developer outputs |
| QA agent tests (runs code) | 9 / 9 (7 assertion failures, 2 crashes) | 0 / 8 developer outputs, **1 / 8 reference solutions** |
| FS-Bench acceptance | 9 / 9 | 0 / 16 |

- Developer agent: 9 runs, 8 returned code, all 8 passed acceptance. 1 run ended without handing back any code, even after two follow-up messages: a process failure, not a code failure.
- Reviewer noise: 6 of 9 RETURN verdicts also listed items the requirement does not ask for (robustness ideas, malformed input).
- QA false failure: the t04 test assumed `#EXT-X-STREAM-INF` comes right after `#EXTM3U`; the reference solution adds `#EXT-X-VERSION:3`, which the spec allows.
- Cost of a role call: every subagent call reported 53–61K tokens, almost all of it fixed context (instructions and tool definitions), not the task. 34 calls ≈ 1.96M tokens. Median wall time: developer 11.1 s, reviewer 5.6 s, QA author 16.7 s.

## Limits
Small, well-specified tasks with written specs; seeded bugs violate the spec visibly. Real tasks have ambiguous requirements, so real return rates differ (the article cites our production pipeline: 29.8% of tasks returned at review, 28.9% at testing). One run per case, no confidence intervals. Model routing inside the harness is as requested; we did not verify it independently.

## Files
`results.json` (verdicts per case), `developer_outputs/`, `qa_tests/`, `prompts.md`, `run_gates.py`.
