-- Load the sample data. The demo page runs the same statements on files it registers in the browser.
CREATE OR REPLACE TABLE accounts AS SELECT * FROM read_csv_auto('data/accounts.csv', header = true, all_varchar = false, types = {'opp_close_date': 'DATE'});
CREATE OR REPLACE TABLE reps AS SELECT * FROM read_csv_auto('data/reps.csv', header = true);
CREATE OR REPLACE TABLE lexicon AS SELECT * FROM read_csv_auto('data/lexicon.csv', header = true, types = {'term': 'VARCHAR', 'weight': 'INTEGER'});
CREATE OR REPLACE TABLE routing_rules AS SELECT * FROM read_csv_auto('data/routing_rules.csv', header = true);
CREATE OR REPLACE TABLE owners AS SELECT * FROM read_csv_auto('data/owners.csv', header = true);
CREATE OR REPLACE TABLE sla AS SELECT * FROM read_csv_auto('data/sla.csv', header = true);
CREATE OR REPLACE TABLE kb_articles AS SELECT * FROM read_csv_auto('data/kb_articles.csv', header = true, all_varchar = true);
CREATE OR REPLACE TABLE settings AS SELECT * FROM read_csv_auto('data/settings.csv', header = true, all_varchar = true);
CREATE OR REPLACE TABLE live_asks (version VARCHAR, request_id VARCHAR, ask_no BIGINT, category VARCHAR, score DOUBLE, ask_text VARCHAR, sorted_by VARCHAR);
