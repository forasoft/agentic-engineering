# Best Local LLM for Coding (2026): 8 Models Tested

Material for the article [Best Local LLM for Coding (2026): 8 Models Tested](https://www.forasoft.com/blog/article/best-local-llm-for-coding) (Fora Soft blog, series *Beyond Vibe Coding: AI-Native Software Engineering*).

**Checked:** 2026-12-20 · measurements ran 2026-12-18 · next re-check ≤ 2027-03-20.

## What's here

| File | What it is |
|---|---|
| `analyze.py` | Computes the derived metrics used in the article from FS-Bench raw results: seconds of model time per passing solution (each timeout charged the 1,200 s limit), timeouts, median output and reasoning length, and the memory-bandwidth ceiling for generation speed next to the measured speed |
| `derived.csv` | Output of `analyze.py` for the run used in the article |

The benchmark itself (tasks, checkers, runner, raw results) lives in [`fs-bench/`](../../fs-bench/). The run used here is [`fs-bench/results/20261218-1548-clean/`](../../fs-bench/results/20261218-1548-clean/): 8 models, 12 code tasks + 8 tool-calling scenarios, 3 runs each, 480 requests.

## Setup of the run

- Apple M4 Max, 128 GB unified memory, macOS 27.0
- Ollama 0.40.22, native API; temperature 0, seed = run number, context 16,384 tokens, 20-minute timeout per request (a timeout counts as a failure)
- Models are examples as of December 2026. Community abliterated/uncensored builds were tested because we keep them for security testing; we do not link to their weights.

## Reproduce

```bash
git clone https://github.com/forasoft/agentic-engineering.git
cd agentic-engineering/fs-bench
python3 selftest.py
python3 run.py --models <model-a>,<model-b> --runs 3 --num-ctx 16384
python3 report.py results/<timestamp>
python3 ../articles/best-local-llm-for-coding/analyze.py results/<timestamp> > derived.csv
```

`analyze.py` uses 546 GB/s (Apple's published peak bandwidth for M4 Max) for the ceiling; change `BANDWIDTH_GBS` for other machines.

## Limits

Not measured in this run: the same model at two quantization levels, effective long-context quality, multi-step agent loops. Peak system memory is not usable (88.5 GB was in use before the run); use `model_mem_gb`.

License: MIT (see repository root).
