-- Bronze: raw files as delivered, no changes.
CREATE OR REPLACE TABLE bronze_orders            AS SELECT * FROM read_csv_auto('data/raw/orders.csv');
CREATE OR REPLACE TABLE bronze_refunds           AS SELECT * FROM read_csv_auto('data/raw/refunds.csv');
CREATE OR REPLACE TABLE bronze_ingredient_costs  AS SELECT * FROM read_csv_auto('data/raw/ingredient_costs.csv');
CREATE OR REPLACE TABLE bronze_fulfilment_costs  AS SELECT * FROM read_csv_auto('data/raw/fulfilment_costs.csv');
CREATE OR REPLACE TABLE bronze_fx_rates          AS SELECT * FROM read_csv_auto('data/raw/fx_rates.csv');
CREATE OR REPLACE TABLE bronze_gl_revenue        AS SELECT * FROM read_csv('data/raw/gl_revenue.csv', header=true, types={'month': 'VARCHAR'});
