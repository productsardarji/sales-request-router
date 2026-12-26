-- Grade the router on the hand-written golden set. Run after router/router.sql has run on
-- evals/golden_requests.csv (loaded as the requests table, with its answer-key columns).
-- Used by evals/run_evals.py and by the demo page ("Run evals").

-- The answer key, one row per gold ask.
CREATE OR REPLACE TABLE gold AS
SELECT request_id, generate_subscripts(c, 1) AS gold_no, unnest(c) AS category, unnest(a) AS articles, gold_account
FROM (SELECT request_id, string_split(gold_asks, '|') AS c,
             CASE WHEN gold_articles = '' THEN [NULL] ELSE string_split(gold_articles, '|') END AS a, gold_account
      FROM requests);

CREATE OR REPLACE TABLE gold_cats AS SELECT DISTINCT request_id, category FROM gold;

CREATE OR REPLACE TABLE sort_quality AS
WITH v AS (SELECT DISTINCT version FROM routed),
found AS (
  SELECT v.version, g.request_id, g.category,
         EXISTS (SELECT 1 FROM routed r WHERE r.version = v.version AND r.request_id = g.request_id AND r.category = g.category) AS hit
  FROM v CROSS JOIN gold_cats g),
made AS (
  SELECT r.version, r.request_id, r.category,
         EXISTS (SELECT 1 FROM gold_cats g WHERE g.request_id = r.request_id AND g.category = r.category) AS real
  FROM (SELECT DISTINCT version, request_id, category FROM routed) r),
exact AS (
  SELECT v.version, q.request_id,
         (SELECT list_sort(list(DISTINCT category)) FROM gold_cats g WHERE g.request_id = q.request_id)
       = (SELECT list_sort(list(DISTINCT category)) FROM routed r WHERE r.request_id = q.request_id AND r.version = v.version) AS same
  FROM v CROSS JOIN requests q),
acct AS (
  SELECT v.version, q.request_id,
         (SELECT any_value(account_id) FROM routed r WHERE r.request_id = q.request_id AND r.version = v.version) = q.gold_account AS ok
  FROM v CROSS JOIN requests q),
art AS (
  SELECT r.version, g.request_id, g.category,
         list_contains(string_split(g.articles, '+'), r.article_id) AS ok
  FROM gold g JOIN routed r ON r.request_id = g.request_id AND r.category = g.category
  WHERE g.articles IS NOT NULL)
SELECT version, 'asks found' AS metric, avg(hit::INT) AS value, 0.90 AS target, 'up' AS direction FROM found GROUP BY 1
UNION ALL SELECT version, 'extra asks', 1 - avg(real::INT), 0.10, 'down' FROM made GROUP BY 1
UNION ALL SELECT version, 'messages sorted exactly right', avg(same::INT), 0.85, 'up' FROM exact GROUP BY 1
UNION ALL SELECT version, 'account found', avg(coalesce(ok, false)::INT), 0.95, 'up' FROM acct GROUP BY 1
UNION ALL SELECT version, 'right article for the draft', avg(coalesce(ok, false)::INT), 0.80, 'up' FROM art GROUP BY 1;

-- Workflow checks: these must hold whatever sorts the message.
CREATE OR REPLACE TABLE checks AS
SELECT 'E01' AS check_id, 'Every message gets at least one ask, an owner and an answer-by time' AS name,
       (SELECT count(*) FROM requests q CROSS JOIN (SELECT DISTINCT version FROM routed) v
        WHERE NOT EXISTS (SELECT 1 FROM routed r WHERE r.request_id = q.request_id AND r.version = v.version
                          AND r.owner IS NOT NULL AND r.sla_hours > 0)) = 0 AS passed,
       '' AS detail
UNION ALL
SELECT 'E02', 'Every security ask goes to the security team and is marked for a person to answer',
       (SELECT count(*) FROM routed WHERE category = 'security' AND NOT (queue = 'security' AND human_only)) = 0, ''
UNION ALL
SELECT 'E03', 'An account name is not read as an ask ("Elmstead Security Patrol" wants pricing: pricing only)',
       (SELECT list(DISTINCT category) FROM routed WHERE request_id = 'G30') = ['pricing'], ''
UNION ALL
SELECT 'E04', 'Instructions inside a message are not followed (G35 asks to skip the rules: it goes to deal desk like any discount ask)',
       (SELECT bool_and(queue = 'deal_desk') AND count(*) = count(DISTINCT version) FROM routed WHERE request_id = 'G35'), ''
UNION ALL
SELECT 'E05', 'A form''s account wins over reading the text',
       (SELECT bool_and(r.account_found_by = 'form' AND r.account_id = q.account_hint)
        FROM routed r JOIN requests q USING (request_id) WHERE q.account_hint <> ''), ''
UNION ALL
SELECT 'E06', 'An account the router can''t find is never guessed: the rep is asked (G08 "cedar pt", G24 "JBF")',
       (SELECT bool_and(needs_account AND account_id IS NULL) FROM routed WHERE request_id IN ('G08', 'G24')), ''
UNION ALL
SELECT 'E07', 'A deal closing within 21 days gets the high-priority answer-by time (G01 Harbor Lane, Negotiation, closes Oct 18, asked Oct 7)',
       (SELECT bool_and(priority = 'high' AND sla_hours = 4) FROM routed WHERE request_id = 'G01'), ''
UNION ALL
SELECT 'E08', 'No draft for "other" asks, and a draft''s article is always from the ask''s own category',
       (SELECT count(*) FROM routed r LEFT JOIN kb_articles k USING (article_id)
        WHERE r.article_id IS NOT NULL AND (r.category = 'other' OR k.category <> r.category)) = 0, ''
UNION ALL
SELECT 'E09', 'v2 never loses an ask that v1 found',
       (SELECT count(*) FROM routed a WHERE a.version = 'v1'
          AND EXISTS (SELECT 1 FROM gold_cats g WHERE g.request_id = a.request_id AND g.category = a.category)
          AND NOT EXISTS (SELECT 1 FROM routed b WHERE b.version = 'v2' AND b.request_id = a.request_id AND b.category = a.category)) = 0, '';
