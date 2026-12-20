# Who tests the AI that writes the tests? (experiment)

Data and code for the article **[AI Unit Test Generation: Who Tests the AI's Tests?](https://www.forasoft.com/blog/article/ai-unit-test-generation-mutation-testing)** (Fora Soft, 2026-12-20).

**Checked:** 2026-12-20 · Python 3.13, pytest 9.1.1, Hypothesis 6.177.1, coverage.py 7.18.0, mutmut 3.10.0 · cloud sandbox, 2 vCPU, Linux.
Models are examples on that date (Claude Opus 5.5 and Claude Sonnet 5.5 as subagents); models change every few weeks.

## What it is

Five small media modules from [FS-Bench](../../fs-bench) (SDP codecs, HLS media playlist validation, ONVIF motion event, RTP sequence loss, HLS segment lookup). For each module there is a correct reference (`ref/`), a shipped buggy version (`buggy/`, from the FS-Bench checker self-test) and 12 single-defect variants (`defects/`, each confirmed by the FS-Bench checker).

Agents wrote pytest suites in five modes, 3 independent sessions each (`runs/<mode>-r<k>/tests/`, prompts in `prompts/`):

| Mode | Set-up | Model | Tests per run | Defects caught | Line coverage | Mutation score (adjusted) | Tests failing on correct code |
|---|---|---|---:|---:|---:|---:|---:|
| A | Same model, spec + shipped code | Claude Opus 5.5 | 136 | 12/12 | 99.3% | 96.4% | 0.0 |
| B | Same model, spec only | Claude Opus 5.5 | 163 | 12/12 | 99.3% | 96.6% | 0.7 |
| C | Different model, spec only | Claude Sonnet 5.5 | 136 | 12/12 | 99.3% | 96.5% | 0.7 |
| D | Same model, code only (no spec) | Claude Opus 5.5 | 92 | 9/12 | 99.2% | 93.5% | 8.0 |
| E | Same agent writes code, then its tests | Claude Opus 5.5 | 113 | 12/12 | 99.5% | 96.6% | 11.7 |

Mutation score is killed / (370 mutants − 22 equivalent). Equivalent mutants were triaged by hand (`harness/triage.sh`, `results/never_killed_*.json`).

## How a suite is scored (`harness/score.py`)

1. Run the suite on the correct reference; tests that fail there are set aside (`results/ref_failures.json`, classified with `harness/classify.py`).
2. The remaining "clean" suite runs on the shipped buggy module and on each of the 12 defects (caught = any failure).
3. Line and branch coverage on the reference (coverage.py).
4. mutmut 3.10 on the reference with the clean suite.

Mode E's 35 failures on correct code = 34 tests pinning unspecified behavior + 1 Hypothesis property in E-r2 rtp_loss that failed once in the scoring run and passed on 4 re-runs (row added to `ref_failures.json`).

The RTP thresholds in `spec/rtp_loss.md` paraphrase RFC 3550 Appendix A.1 ("within 3000", "up to 100 behind"); the reference follows the RFC code (`delta < 3000`, reorder only if `delta > 65536 - 100`). Two spec-only suites followed the paraphrase.

One mutmut run (D-r2, segment_lookup) returned 0/0 on the first pass; a manual re-run gave 17/17, recorded in `scores_all.json` with a note.

## Run it

```bash
pip install pytest hypothesis pytest-cov mutmut==3.10.0
cd articles/ai-unit-test-generation-mutation-testing
python3 harness/score.py C-r2          # one run; no args = all 15 runs (about 15-20 min on 2 vCPU)
bash harness/triage.sh rtp_loss A-r1   # show never-killed mutants for a module
cd example && python3 -m pytest -q && mutmut run   # property test for the SDP parser: 76/82 mutants
```

`FSB` can point to another FS-Bench checkout (default: `../../fs-bench`).

## Limits

Small modules (7-35 lines), Python only, 3 runs per mode, one shipped bug set written by people. StrykerJS and PIT were not run. Treat the numbers as a careful small study, not a model benchmark.

License: MIT (repository root).
