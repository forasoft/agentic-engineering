# AI agent benchmark for multimedia code: inside FS-Bench v0.1

Material for the article [AI Agent Benchmark for Video Code: Inside FS-Bench v0.1](https://www.forasoft.com/blog/article/agentic-coding-benchmark-multimedia) (Fora Soft, December 2026).

**Checked:** 2026-12-20. **Data:** the FS-Bench v0.1 run of 2026-12-18 ([`../../fs-bench/results/20261218-1548-clean/`](../../fs-bench/results/20261218-1548-clean/)): Apple M4 Max, 128 GB, macOS 27.0, Ollama 0.40.22, temperature 0, 16,384-token context, 1,200 s timeout, 3 runs, 8 local models. Model names are examples as of that date.

## What's here

| File | Contents |
|---|---|
| `analyze_bench.py` | Methodology analysis, standard library only (Python 3.9+): failure taxonomy, pass rate with 95% bootstrap interval over tasks, run agreement, task difficulty and discrimination, pairwise differences, tasks needed for a given interval, mutation testing of the checkers |
| `results/failure_taxonomy.csv` | Per model: pass, wrong, crash, no code returned, timeout |
| `results/pass_rate_ci.csv` | Pass rate, 95% interval, runs that agree, first-run pass rate |
| `results/pairwise.csv` | Differences between neighbouring models with 95% intervals |
| `results/task_stats.csv` | Mean pass rate, discrimination r, models with any pass |
| `results/tasks_needed.csv` | Tasks needed for ±10 and ±15 point intervals |
| `results/toolcall.csv` | Tool-call pass rate per model |
| `results/checker_mutation.csv`, `checker_mutation_detail.csv` | 177 mutants of the reference solutions and whether each checker rejected them |
| `checker_gaps.md` | Manual triage of the 31 surviving mutants: 19 equivalent, 12 real gaps, with fixes for v0.2 |

## Run it

```bash
cd fs-bench
python3 ../articles/agentic-coding-benchmark-multimedia/analyze_bench.py \
  --raw results/20261218-1548-clean/raw.jsonl --bench . --out /tmp/fsb-analysis
```

Takes a few seconds. Bootstrap intervals use a fixed seed (7), so the numbers match the article. Add `--skip-mutation` to skip the checker test.

## Notes

- "No code returned" means the model used its token budget (or generated without stopping) and never produced the requested function. Two 176B builds hit the 16,384-token context on the same tasks in all three runs.
- The raw log stores pass or fail per attempt, not the generated code, so v0.1 cannot be re-scored with stricter checkers. The fixes in `checker_gaps.md` apply from v0.2.

MIT license, like the rest of the repository.
