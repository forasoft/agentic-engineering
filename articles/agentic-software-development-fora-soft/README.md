# How We Build Production Software with AI Agents: data and scripts

Material behind the article [Agentic Software Development: How We Ship with AI Agents](https://www.forasoft.com/blog/article/agentic-software-development-fora-soft) on the Fora Soft blog.

**Checked:** 2026-12-19. **Data period:** 2026-12-01 to 2026-12-18 (18 December is a partial day).
**Requirements:** Python 3.9+, standard library only.

## What's here

| File | What it is |
|---|---|
| `token_cost.py` | Prices a coding-agent token log at public API list prices and splits tokens vs dollars by component (fresh input, output, cache write, cache read) |
| `data/token_usage_2026-12-01_18.csv` | Our team's daily token usage by CLI and model, exported with [ccusage](https://github.com/ryoppippi/ccusage) from local Claude Code, Codex and OpenCode logs. Aggregated: no prompts, code or project names |
| `return_stats.py` | Computes return-rate metrics (tasks sent back by review or testing, first-pass acceptance, returns per task) from a task event log. `--demo` runs on synthetic data |
| `pipeline.example.yaml` | A simplified, human-readable description of our agent roles, an example model per role and the five decisions only people make |

## Reproduce the article's numbers

```bash
python3 token_cost.py data/token_usage_2026-12-01_18.csv
# claude-opus-5-5  9.30B tokens  $3,593 - $4,231
#   cache_read 97.3% of tokens, 46.3% of dollars ...
# TOTAL (priced)   $5,027 - $5,905

python3 token_cost.py data/token_usage_2026-12-01_18.csv --model claude-opus-5-5 --dates 2026-12-12 2026-12-13
# claude-opus-5-5  3.64B tokens  $1,377 - $1,607
```

`return_stats.py` is the method behind the return statistics in the article (205 tasks, 46.3% returned at least once, 25.3% of check passes ended in a return). The raw task history belongs to an internal project and is not published; run the script on your own tracker export.

## Caveats

- **List prices, not invoices.** We work on subscriptions. Costs here are what the same tokens would cost through the API at prices checked on 2026-12-18 (USD per 1M tokens): Opus 5.5 $4 in / $20 out / $5 or $8 cache write / $0.20 cache read; Fable 5.2 $8 / $40 / $10 or $16 / $0.20; Sonnet 5 $2 / $10 / $2.50 or $4 / $0.20; GPT-6.1 Sol $2 / $10, cached input $0.10.
- **Cache-write range.** Logs don't record whether a cache write used the 5-minute or 1-hour TTL, so every cost is a range.
- **Not priced:** DeepSeek v4.1 Flash runs on an Ollama Cloud subscription (1.52B tokens in the period); GPT-5.6 Luna and GPT-6.2 Sol (about 36M tokens together) have no list price in the report.
- **Lower bound.** Sessions outside the folders the export scanned are missing.
- **Models are an example as of the date above.** They change every few weeks.

MIT license, see the repository root.
