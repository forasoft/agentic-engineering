-- Eight metrics over one event table. PostgreSQL / DuckDB syntax.
-- task_events(task_id text, ts timestamp, event text, stage text, result text, reason text, value double)
-- event: created | check | accepted | deploy | escaped_defect | human_minutes | cost_usd

-- 1. Flow: first-pass acceptance, rework, lead time
WITH checks AS (
  SELECT task_id,
         COUNT(*)                                  AS checks,
         COUNT(*) FILTER (WHERE result = 'return') AS returns
  FROM task_events WHERE event = 'check'
  GROUP BY task_id
),
lead AS (
  SELECT task_id,
         EXTRACT(EPOCH FROM MAX(ts) FILTER (WHERE event = 'accepted')
                          - MIN(ts) FILTER (WHERE event = 'created')) / 3600.0 AS lead_hours
  FROM task_events GROUP BY task_id
)
SELECT
  COUNT(*)                                                    AS tasks_checked,
  ROUND(100.0 * AVG(CASE WHEN c.returns = 0 THEN 1 ELSE 0 END), 1) AS first_pass_acceptance_pct,
  ROUND(SUM(c.returns) * 1.0 / COUNT(*), 2)                   AS returns_per_task,
  ROUND(100.0 * SUM(c.returns) / SUM(c.checks), 1)            AS checks_ending_in_return_pct,
  PERCENTILE_CONT(0.5)  WITHIN GROUP (ORDER BY l.lead_hours)  AS lead_time_median_h,
  PERCENTILE_CONT(0.85) WITHIN GROUP (ORDER BY l.lead_hours)  AS lead_time_p85_h
FROM checks c JOIN lead l USING (task_id);

-- 2. Why tasks came back (label returns, or rework mixes bugs with merge conflicts)
SELECT stage, COALESCE(NULLIF(reason, ''), 'unlabelled') AS reason, COUNT(*) AS returns
FROM task_events WHERE event = 'check' AND result = 'return'
GROUP BY 1, 2 ORDER BY returns DESC;

-- 3. Cost per accepted task and human minutes per accepted task ($60 per human hour)
WITH acc AS (SELECT DISTINCT task_id FROM task_events WHERE event = 'accepted')
SELECT
  ROUND((SUM(value) FILTER (WHERE event = 'cost_usd')
       + SUM(value) FILTER (WHERE event = 'human_minutes') / 60.0 * 60) / (SELECT COUNT(*) FROM acc), 2) AS cost_per_accepted_task_usd,
  ROUND(SUM(value) FILTER (WHERE event = 'human_minutes') / (SELECT COUNT(*) FROM acc), 1)               AS human_minutes_per_accepted_task
FROM task_events WHERE task_id IN (SELECT task_id FROM acc);

-- 4. Defect escape rate and change failure rate
SELECT
  ROUND(100.0 * COUNT(DISTINCT task_id) FILTER (WHERE event = 'escaped_defect')
        / NULLIF(COUNT(DISTINCT task_id) FILTER (WHERE event = 'accepted'), 0), 1) AS defect_escape_pct,
  ROUND(100.0 * COUNT(*) FILTER (WHERE event = 'deploy' AND result = 'fail')
        / NULLIF(COUNT(*) FILTER (WHERE event = 'deploy'), 0), 1)                  AS change_failure_rate_pct
FROM task_events;
