-- The router: sort, enrich and route sales requests. One file, used three ways: by router/run.py (Python DuckDB),
-- by the evals, and by the demo page (DuckDB in the browser). Both rule versions run in one pass, so every
-- comparison between v1 and v2 is on the same requests.
--
-- Input tables: requests, accounts, reps, lexicon, routing_rules, owners, sla, kb_articles, settings
--   and live_asks (empty unless the sort step came from the Claude API; see router/claude.py)
-- Output table: routed (one row per ask per version)
--
-- v1: one message = one ask. The whole message gets one category.
-- v2: a message is split into parts at sentence ends, ", and", and words like "also", "plus", "separately". Each part
--     that clearly asks for something becomes its own ask and is routed on its own.

-- 1. Which account is this about? A form names it. Slack and email have to be read.
CREATE OR REPLACE TABLE req_account AS
WITH hits AS (
  SELECT r.request_id, a.account_id,
         CASE WHEN r.account_hint = a.account_id THEN 3
              WHEN contains(lower(r.text), lower(a.name)) THEN 2
              WHEN regexp_matches(lower(r.text), '\b' || lower(a.short_name) || '\b') THEN 1 END AS how
  FROM requests r CROSS JOIN accounts a)
SELECT request_id,
       arg_max(account_id, how) AS account_id,
       CASE max(how) WHEN 3 THEN 'form' WHEN 2 THEN 'full name' ELSE 'short name' END AS account_found_by
FROM hits WHERE how IS NOT NULL GROUP BY request_id;

-- 2. Mask the account name before sorting, so "Elmstead Security Patrol" doesn't read as a security ask.
CREATE OR REPLACE TABLE req_clean AS
SELECT r.request_id,
       regexp_replace(regexp_replace(lower(r.text), coalesce('\b' || lower(a.name) || '\b', '^$'), ' [account] ', 'g'),
                      coalesce('\b' || lower(a.short_name) || '\b', '^$'), ' [account] ', 'g') AS masked
FROM requests r LEFT JOIN req_account ra USING (request_id) LEFT JOIN accounts a USING (account_id);

-- 3. Parts of each message. v1 keeps the message whole.
CREATE OR REPLACE TABLE frags AS
SELECT 'v1' AS version, request_id, 1 AS frag_no, masked AS frag FROM req_clean
UNION ALL
SELECT 'v2', request_id, frag_no, frag FROM (
  SELECT request_id, generate_subscripts(parts, 1) AS frag_no, unnest(parts) AS frag
  FROM (SELECT request_id,
               string_split_regex(masked, '(?:[.?!,\x3B])?\s+(?:and also|also|plus|separately|one more thing|oh and)[,:]?\s+|,\s+and\s+|[.?!\x3B]\s+|\n+') AS parts
        FROM req_clean))
WHERE length(trim(frag)) > 0
UNION ALL
-- v3_trial (not shipped): v2 plus a split at every bare "and". Run only to measure it; see ROADMAP.md.
SELECT 'v3_trial', request_id, frag_no, frag FROM (
  SELECT request_id, generate_subscripts(parts, 1) AS frag_no, unnest(parts) AS frag
  FROM (SELECT request_id,
               string_split_regex(masked, '(?:[.?!,\x3B])?\s+(?:and also|also|plus|separately|one more thing|oh and)[,:]?\s+|,?\s+and\s+|[.?!\x3B]\s+|\n+') AS parts
        FROM req_clean))
WHERE length(trim(frag)) > 0;

-- 4. Score each part against the keyword list. A tie goes to the queue with the stricter owner.
CREATE OR REPLACE TABLE frag_scores AS
SELECT f.version, f.request_id, f.frag_no, l.category, sum(l.weight) AS score
FROM frags f JOIN lexicon l ON regexp_matches(f.frag, '\b(?:' || l.term || ')\b')
GROUP BY ALL;

CREATE OR REPLACE TABLE frag_top AS
SELECT version, request_id, frag_no,
       arg_max(category, score + CASE category WHEN 'security' THEN 0.05 WHEN 'deal_desk' THEN 0.04 WHEN 'pricing' THEN 0.03
                                               WHEN 'demo' THEN 0.02 WHEN 'technical' THEN 0.01 ELSE 0 END) AS category,
       max(score) AS score, sum(score) AS total
FROM frag_scores GROUP BY ALL;

-- 5. Asks. v2 keeps every category whose best part scores at least ask_min_score. A part with no clear ask of its
--    own ("they have 6 admins") stays with the ask before it, so the owner sees the whole context. A message with
--    no clear ask at all goes to sales ops as one ask, so nothing is dropped.
CREATE OR REPLACE TABLE frag_cat AS
WITH f AS (
  SELECT f.version, f.request_id, f.frag_no, f.frag, t.score,
         CASE WHEN f.version = 'v1' OR t.score >= (SELECT CAST(value AS DOUBLE) FROM settings WHERE setting = 'ask_min_score')
              THEN t.category END AS strong_cat
  FROM frags f LEFT JOIN frag_top t USING (version, request_id, frag_no))
SELECT version, request_id, frag_no, frag, score, strong_cat,
       coalesce(last_value(strong_cat IGNORE NULLS) OVER w,
                first_value(strong_cat IGNORE NULLS) OVER (PARTITION BY version, request_id ORDER BY frag_no
                                                           ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING)) AS category
FROM f
WINDOW w AS (PARTITION BY version, request_id ORDER BY frag_no ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW);

CREATE OR REPLACE TABLE sorted_asks AS
WITH strong AS (
  SELECT version, request_id, category,
         min(CASE WHEN strong_cat = category THEN frag_no END) AS first_frag,
         max(CASE WHEN strong_cat = category THEN score END) AS score,
         string_agg(trim(frag), ' / ' ORDER BY frag_no) AS ask_text
  FROM frag_cat WHERE category IS NOT NULL GROUP BY ALL),
fallback AS (
  SELECT c.request_id, v.version, 'other' AS category, 1 AS first_frag, 0 AS score, trim(c.masked) AS ask_text
  FROM req_clean c CROSS JOIN (SELECT DISTINCT version FROM frags) v
  WHERE NOT EXISTS (SELECT 1 FROM strong s WHERE s.request_id = c.request_id AND s.version = v.version))
SELECT version, request_id, row_number() OVER (PARTITION BY version, request_id ORDER BY first_frag) AS ask_no,
       category, score, ask_text, 'keywords' AS sorted_by
FROM (SELECT version, request_id, category, first_frag, score, ask_text FROM strong
      UNION ALL SELECT version, request_id, category, first_frag, score, ask_text FROM fallback);

-- 5b. When the sort came from the Claude API, its asks replace the keyword asks for that version.
--     live_asks has the same columns as sorted_asks; the runner creates it (empty unless --live).
CREATE OR REPLACE TABLE asks AS
SELECT * FROM sorted_asks s
WHERE NOT EXISTS (SELECT 1 FROM live_asks l WHERE l.version = s.version AND l.request_id = s.request_id)
UNION ALL SELECT version, request_id, ask_no, category, score, ask_text, sorted_by FROM live_asks;

-- 6. Repeats: same rep, same account, same first ask, within dedupe_hours of an earlier request.
CREATE OR REPLACE TABLE repeats AS
WITH firsts AS (
  SELECT a.version, r.request_id, r.rep_id, r.received_at, ra.account_id, a.category
  FROM requests r JOIN asks a ON a.request_id = r.request_id AND a.ask_no = 1
  LEFT JOIN req_account ra ON ra.request_id = r.request_id)
SELECT b.version, b.request_id, min(a.request_id) AS repeat_of
FROM firsts b JOIN firsts a
  ON a.version = b.version AND a.rep_id = b.rep_id AND a.account_id IS NOT DISTINCT FROM b.account_id AND a.category = b.category
 AND a.received_at < b.received_at
 AND b.received_at <= a.received_at + to_hours(CAST((SELECT value FROM settings WHERE setting = 'dedupe_hours') AS INTEGER))
GROUP BY ALL;

-- 7. Draft source: the knowledge base article that best matches the ask, if one fits its category.
CREATE OR REPLACE TABLE kb_terms AS
SELECT article_id, category, unnest(string_split(terms, chr(59))) AS term FROM kb_articles;

CREATE OR REPLACE TABLE ask_article AS
WITH s AS (
  SELECT a.version, a.request_id, a.ask_no, k.article_id, count(*) AS hits,
         -- the article's own category counts first, then the number of matching terms
         max(CASE WHEN k.category = a.category THEN 1 ELSE 0 END) AS same_cat
  FROM asks a JOIN kb_terms k ON regexp_matches(a.ask_text, '\b(?:' || k.term || ')\b')
  WHERE a.category <> 'other'
  GROUP BY ALL)
SELECT version, request_id, ask_no, arg_max(article_id, same_cat * 100 + hits * 10 - CAST(substr(article_id, 2) AS INTEGER) / 100.0) AS article_id
FROM s WHERE same_cat = 1 GROUP BY ALL;

-- 8. Route: account context, the most specific routing rule, priority and the answer-by time.
CREATE OR REPLACE TABLE routed AS
WITH ctx AS (
  SELECT a.*, r.received_at, r.rep_id, r.channel, ra.account_id, ra.account_found_by,
         acc.name AS account_name, acc.vehicles, acc.opp_stage, acc.opp_close_date,
         coalesce(acc.segment, 'Mid-market') AS segment, coalesce(acc.region, rep.region) AS region,
         ra.account_id IS NULL AS needs_account
  FROM asks a JOIN requests r USING (request_id) JOIN reps rep ON rep.rep_id = r.rep_id
  LEFT JOIN req_account ra USING (request_id) LEFT JOIN accounts acc ON acc.account_id = ra.account_id),
rule AS (
  SELECT c.version, c.request_id, c.ask_no,
         arg_max(rr.queue, (rr.segment <> '*')::INT + (rr.region <> '*')::INT) AS queue
  FROM ctx c JOIN routing_rules rr
    ON rr.category = c.category AND rr.segment IN (c.segment, '*') AND rr.region IN (c.region, '*')
  GROUP BY ALL)
SELECT c.version, c.request_id, c.ask_no, c.category, c.score, c.ask_text, c.sorted_by,
       c.received_at, c.rep_id, c.channel, c.account_id, c.account_name, c.account_found_by, c.needs_account,
       c.segment, c.region, c.vehicles, c.opp_stage, c.opp_close_date,
       rule.queue, o.owner, o.role AS owner_role,
       CASE WHEN c.opp_stage IN ('Proposal', 'Negotiation')
             AND date_diff('day', CAST(c.received_at AS DATE), c.opp_close_date)
                 BETWEEN 0 AND (SELECT CAST(value AS INTEGER) FROM settings WHERE setting = 'close_window_days')
            THEN 'high' ELSE 'normal' END AS priority,
       CASE WHEN c.opp_stage IN ('Proposal', 'Negotiation')
             AND date_diff('day', CAST(c.received_at AS DATE), c.opp_close_date)
                 BETWEEN 0 AND (SELECT CAST(value AS INTEGER) FROM settings WHERE setting = 'close_window_days')
            THEN s.high_hours ELSE s.normal_hours END AS sla_hours,
       aa.article_id, kb.title AS article_title, kb.body AS article_body,
       rp.repeat_of,
       c.category = 'security' AS human_only
FROM ctx c
JOIN rule USING (version, request_id, ask_no)
JOIN owners o ON o.queue = rule.queue
JOIN sla s ON s.category = c.category
LEFT JOIN ask_article aa USING (version, request_id, ask_no)
LEFT JOIN kb_articles kb ON kb.article_id = aa.article_id
LEFT JOIN repeats rp ON rp.version = c.version AND rp.request_id = c.request_id;
