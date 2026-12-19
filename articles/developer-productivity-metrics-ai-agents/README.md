# Developer productivity metrics for AI coding agents

Companion code and data for the Fora Soft article
[How to Measure AI Coding Agent Productivity](https://www.forasoft.com/blog/article/developer-productivity-metrics-ai-agents).

Checked: 2026-12-19 · Python 3.10+ (standard library only) · SQL tested on DuckDB 1.x, written for PostgreSQL syntax · MIT licence.

## What's here

| File | What it is |
|---|---|
| `metrics.py` | Calculator for the eight metrics (lead time, cost per accepted task, first-pass acceptance, rework, defect escape, change failure rate, human minutes, accepted tasks per week) from a task event CSV. Warns when more than 20% of returns have no reason. |
| `queries.sql` | The same metrics as SQL over one `task_events` table. |
| `sample_task_events.csv` | **Synthetic** sample (12 tasks, 10 deployments) to try the tools. Not real project data. |
| `pilot_checklist.md` | The six-week pilot design from the article. |
| `content_pipeline_stats.py` | Script behind Figure 3: output vs outcome for our blog-maintenance agents. The raw logs stay private; aggregates are in `results/`. |
| `results/content_pipeline_results.json` | Aggregates: 1,030 refresh runs, 411 figure runs, 935 readings over 678 pages (Oct 8 to Dec 19, 2026). |
| `results/agent_tasks_205.json` | The 205-task return statistics from one internal project (first-pass acceptance 53.7%). |
| `results/series_pipeline.csv` | Review and escape data for the first eight articles of this series. |
| `results/sample_metrics.json` | Calculator output on the synthetic sample. |

## Event schema

One CSV row per event: `task_id, ts, event, stage, result, reason, value`.

| event | stage | result | reason | value |
|---|---|---|---|---|
| created | | | | |
| check | review / test / ... | pass / return | why it came back | |
| accepted | | | | |
| deploy (task_id may be empty) | | ok / fail | | |
| escaped_defect | | | | |
| human_minutes | | | | minutes |
| cost_usd | | | | USD |

Map your Jira, GitHub, Linear or orchestrator export to these columns. Use a fixed list of return reasons, for example `code_bug, missed_edge_case, spec_misread, merge_conflict, infra_flake, missing_tool_or_decision, style`.

## Run

```bash
python3 metrics.py sample_task_events.csv --rate 60          # table
python3 metrics.py sample_task_events.csv --rate 60 --json   # JSON for a dashboard

pip install duckdb
python3 -c "import duckdb; c=duckdb.connect(); c.execute(\"CREATE TABLE task_events AS SELECT task_id, CAST(ts AS TIMESTAMP) ts, event, stage, result, reason, TRY_CAST(value AS DOUBLE) value FROM read_csv('sample_task_events.csv', all_varchar=true)\"); [print(c.execute(q).fetchall()) for q in open('queries.sql').read().split(';') if 'SELECT' in q]"
```

`--rate` is the loaded cost of one human hour in USD. The percentile in `metrics.py` is nearest-rank; the SQL uses interpolation, so the 85th percentile can differ slightly.
