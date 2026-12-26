-- Load the simulated pilot for metrics/metrics.sql. The demo page runs the same statements on files it registers.
CREATE OR REPLACE TABLE outcomes AS SELECT * FROM read_csv_auto('data/pilot/ask_outcomes.csv', header = true, types = {'article_id': 'VARCHAR'});
CREATE OR REPLACE TABLE preqs AS SELECT * FROM read_csv_auto('data/pilot/pilot_requests.csv', header = true, types = {'thumbs': 'VARCHAR'});
CREATE OR REPLACE TABLE rasks AS SELECT * FROM read_csv_auto('data/pilot/router_asks.csv', header = true);
CREATE OR REPLACE TABLE targets AS SELECT * FROM read_csv_auto('data/targets.csv', header = true, types = {'target': 'DOUBLE'});
CREATE OR REPLACE TABLE model_prices AS SELECT * FROM read_csv_auto('data/model_prices.csv', header = true);
CREATE OR REPLACE TABLE token_estimates AS SELECT * FROM read_csv_auto('data/token_estimates.csv', header = true);
CREATE OR REPLACE TABLE reps AS SELECT * FROM read_csv_auto('data/reps.csv', header = true);
CREATE OR REPLACE TABLE kickoff AS SELECT * FROM read_csv_auto('data/kickoff.csv', header = true);
