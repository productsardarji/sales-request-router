-- Success metrics for the simulated pilot. Run by metrics/run_metrics.py and, unchanged, by the demo page
-- ("Re-run the metrics in this browser"). Inputs (loaded by metrics/load.sql):
--   outcomes     data/pilot/ask_outcomes.csv     one row per ask per scenario
--   preqs        data/pilot/pilot_requests.csv   one row per pilot request: router or DM, thumbs
--   rasks        data/pilot/router_asks.csv      asks the router made per request and version
--   targets, model_prices, token_estimates
-- Columns of the scorecard:
--   before     Sep 8 to Oct 2, the old shared channel
--   pilot_v1   pilot weeks 1 to 3 (v1 live), every ask the team sent, router or not
--   pilot_v2   pilot weeks 4 to 6 (v2 live), same
--   replay_v1 / replay_v2   every pilot request through that version, nobody skipping the router
-- Router-only metrics (S2, S3, G1) use only the asks that went through the router.

CREATE OR REPLACE TABLE o AS
SELECT *, CASE WHEN scenario = 'pilot' AND week <= 3 THEN 'pilot_v1'
               WHEN scenario = 'pilot' THEN 'pilot_v2' ELSE scenario END AS col
FROM outcomes;

CREATE OR REPLACE TABLE m_cols AS
SELECT col,
       median(hours) AS m1_hours,
       median(hours) FILTER (WHERE via = 'router') AS m1_router_hours,
       median(hours) FILTER (WHERE via = 'before') AS m1_old_path_hours,
       avg(within_sla::INT) AS s1,
       avg(right_owner_first::INT) FILTER (WHERE via = 'router') AS s2,
       avg(draft_used::INT) FILTER (WHERE via = 'router') AS s3,
       avg(found::INT) FILTER (WHERE category = 'security') AS g2,
       count(*) AS asks,
       count(*) FILTER (WHERE via = 'router') AS router_asks,
       count(*) FILTER (WHERE path = 'rep asked again') AS reasks
FROM o GROUP BY col;

CREATE OR REPLACE TABLE m_extra AS
SELECT CASE r.version WHEN 'v1' THEN 'replay_v1' ELSE 'replay_v2' END AS col,
       sum(n_extra) / sum(n_routed) AS g1
FROM rasks r GROUP BY 1
UNION ALL
SELECT CASE WHEN p.week <= 3 THEN 'pilot_v1' ELSE 'pilot_v2' END, sum(r.n_extra) / sum(r.n_routed)
FROM preqs p JOIN rasks r ON r.request_id = p.request_id AND r.version = p.version
WHERE p.via = 'router' GROUP BY 1;

-- Owner hours spent writing answers, per week of requests. The replays cover the same six weeks, so they compare
-- directly; G3 is v2 over v1.
CREATE OR REPLACE TABLE m_write AS
SELECT col, sum(write) / CASE WHEN col = 'before' THEN 4 WHEN col LIKE 'pilot%' THEN 3 ELSE 6 END AS write_hours_per_week
FROM o GROUP BY col;

-- Estimated Claude API cost per request: one sort call, plus one draft call per ask that has an article.
CREATE OR REPLACE TABLE m_cost AS
WITH per_req AS (
  SELECT request_id, count(*) FILTER (WHERE article_id IS NOT NULL AND article_id <> '') AS drafts
  FROM o WHERE col = 'replay_v2' GROUP BY 1),
price AS (SELECT * FROM model_prices LIMIT 1),
tok AS (SELECT step, input_tokens, cached_input_tokens, output_tokens FROM token_estimates)
SELECT avg(
         (s.input_tokens * p.input_per_mtok + s.output_tokens * p.output_per_mtok) / 1e6
       + r.drafts * (d.input_tokens * p.input_per_mtok + d.cached_input_tokens * p.cache_read_per_mtok
                     + d.output_tokens * p.output_per_mtok) / 1e6) AS g4
FROM per_req r, price p, (SELECT * FROM tok WHERE step = 'sort') s, (SELECT * FROM tok WHERE step = 'draft') d;

-- Adoption, onboarding, retention, engagement (pilot only).
CREATE OR REPLACE TABLE weekly AS
SELECT week, any_value(version) AS version, count(*) AS requests,
       count(*) FILTER (WHERE via = 'router') AS via_router,
       avg((via = 'router')::INT) AS router_share,
       count(DISTINCT rep_id) FILTER (WHERE via = 'router') AS active_reps,
       avg((thumbs = 'up')::INT) FILTER (WHERE thumbs <> '' AND thumbs IS NOT NULL) AS thumbs_up,
       count(*) FILTER (WHERE thumbs <> '' AND thumbs IS NOT NULL) AS thumbs_n
FROM preqs GROUP BY week ORDER BY week;

CREATE OR REPLACE TABLE rep_use AS
SELECT r.rep_id, r.name, k.came_to_kickoff,
       min(p.bh_since_kickoff) FILTER (WHERE p.via = 'router') / 8.0 AS days_to_first,
       bool_or(p.via = 'router' AND p.week <= 2) AS early,
       bool_or(p.via = 'router' AND p.week >= 5) AS late,
       count(*) FILTER (WHERE p.via = 'router') AS router_requests,
       count(*) FILTER (WHERE p.via = 'dm') AS dm_requests
FROM reps r LEFT JOIN kickoff k USING (rep_id) LEFT JOIN preqs p USING (rep_id)
GROUP BY ALL ORDER BY r.rep_id;

CREATE OR REPLACE TABLE m_adopt AS
SELECT (SELECT router_share FROM weekly WHERE week = 6) AS a1,
       (SELECT active_reps FROM weekly WHERE week = 6) AS a2,
       (SELECT count(*) FILTER (WHERE early AND late) / count(*) FILTER (WHERE early) FROM rep_use) AS a3,
       (SELECT median(days_to_first) FROM rep_use) AS a4,
       (SELECT avg((thumbs = 'up')::INT) FILTER (WHERE thumbs <> '' AND thumbs IS NOT NULL AND week >= 4) FROM preqs) AS a5;

-- The scorecard. One row per metric; "result" is the column each target is judged on.
CREATE OR REPLACE TABLE scorecard AS
WITH c AS (SELECT * FROM m_cols LEFT JOIN m_extra USING (col) LEFT JOIN m_write USING (col)),
v AS (
  SELECT 'M1' AS metric_id, col, m1_hours AS value FROM c
  UNION ALL SELECT 'S1', col, s1 FROM c
  UNION ALL SELECT 'S2', col, s2 FROM c WHERE col <> 'before'
  UNION ALL SELECT 'S3', col, s3 FROM c WHERE col <> 'before'
  UNION ALL SELECT 'G1', col, g1 FROM c WHERE col <> 'before'
  UNION ALL SELECT 'G2', col, g2 FROM c
  UNION ALL SELECT 'G3', col, write_hours_per_week FROM c),
w AS (PIVOT v ON col IN ('before', 'pilot_v1', 'pilot_v2', 'replay_v1', 'replay_v2') USING first(value) GROUP BY metric_id),
base AS (SELECT * FROM w
         UNION ALL SELECT 'G4', NULL, NULL, NULL, NULL, g4 FROM m_cost
         UNION ALL SELECT 'A1', NULL, (SELECT avg(router_share) FROM weekly WHERE week <= 3), a1, NULL, NULL FROM m_adopt
         UNION ALL SELECT 'A2', NULL, (SELECT active_reps FROM weekly WHERE week = 3), a2, NULL, NULL FROM m_adopt
         UNION ALL SELECT 'A3', NULL, NULL, a3, NULL, NULL FROM m_adopt
         UNION ALL SELECT 'A4', NULL, NULL, a4, NULL, NULL FROM m_adopt
         UNION ALL SELECT 'A5', NULL, (SELECT avg((thumbs = 'up')::INT) FILTER (WHERE thumbs <> '' AND thumbs IS NOT NULL AND week <= 3) FROM preqs), a5, NULL, NULL FROM m_adopt)
SELECT t.metric_id, t.role, t.metric, t.unit, t.direction, t.target, b.before, b.pilot_v1, b.pilot_v2, b.replay_v1, b.replay_v2,
       CASE t.metric_id WHEN 'M1' THEN b.pilot_v2 / b.before
                        WHEN 'G3' THEN b.replay_v2 / b.replay_v1
                        WHEN 'G4' THEN b.replay_v2
                        ELSE b.pilot_v2 END AS result,
       CASE t.metric_id WHEN 'M1' THEN 'pilot weeks 4-6 / before'
                        WHEN 'G3' THEN 'replay v2 / replay v1'
                        WHEN 'G4' THEN 'replay v2 (estimate)'
                        WHEN 'A1' THEN 'pilot week 6' WHEN 'A2' THEN 'pilot week 6'
                        WHEN 'A3' THEN 'pilot weeks 1-2 to 5-6' WHEN 'A4' THEN 'pilot'
                        ELSE 'pilot weeks 4-6' END AS judged_on
FROM targets t JOIN base b USING (metric_id);

CREATE OR REPLACE TABLE scorecard_final AS
SELECT *, CASE WHEN direction = 'down' THEN result <= target ELSE result >= target END AS met
FROM scorecard
ORDER BY CASE role WHEN 'main' THEN 0 WHEN 'driver' THEN 1 WHEN 'guardrail' THEN 2 ELSE 3 END, metric_id;
