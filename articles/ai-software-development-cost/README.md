# The real cost of AI-powered software development

Code and data for the Fora Soft article
[AI Software Development Cost: Tokens Are the Cheap Part](https://www.forasoft.com/blog/article/ai-software-development-cost).

Checked: 2026-12-19. Model prices change every few weeks; the prices in `cost_from_logs.py`
are API list prices on 2026-12-18 and are an example, not a recommendation.

## What is here

| File | What it is |
|---|---|
| `token_usage_by_day_2026-12-01_18.csv` | Per-day token counts of our team's coding agents (Claude Code, Codex, OpenCode), Dec 1-18, 2026, exported with [ccusage](https://github.com/ryoppippi/ccusage) from local logs. Dec 18 is a partial day. Lower bound. |
| `cost_from_logs.py` | Prices those tokens at API list price. Cache writes are not split into 5-minute and 1-hour writes in the logs, so cost is a range. |
| `cost_results.json` | Output: tokens and cost range per model, Opus 5.5 per day. |
| `cpaf_model.py` | Cost per accepted feature (CPAF) model: attempts = 1 / first-pass rate. |
| `cpaf_sweep_tokens5.json`, `cpaf_sweep_tokens20.json` | CPAF for first-pass rates 30-90% at $5 and $20 of tokens per attempt (Figure 3 of the article). |

## Run

Python 3.9+, no dependencies.

```bash
python3 cost_from_logs.py token_usage_by_day_2026-12-01_18.csv > cost_results.json
python3 cpaf_model.py                      # our measured first-pass rate, 53.7%
python3 cpaf_model.py --p 0.8 --rate 80    # your rate card
python3 cpaf_model.py --sweep --tokens 20
```

## Results (2026-12-19)

- Models with a known price, Dec 1-18: **$5,027 - 5,905** at API list price.
- Claude Opus 5.5: cache reads 97.3% of tokens / 43-50% of cost; cache writes 2.3% / 30-40%; output 0.4% / 17-20%.
- Opus 5.5 on Dec 12-13: 3.64 billion tokens, **$1,377 - 1,607** at list price.
- CPAF at $100/h, 20 min review per check, 15 min per return, $5 tokens per attempt: $92.94 at 53.7% first pass, $54.17 at 80%.

## Caveats

These are estimates at list price, not invoices: we work on subscriptions. DeepSeek (Ollama Cloud subscription)
and two small OpenAI models are not priced. The money inputs of `cpaf_model.py` are illustrative defaults;
replace them with your own rate card and logs.

License: MIT (see repository root).
