# Databricks notebook source
# MAGIC %md
# MAGIC # Finance data product (Databricks version)
# MAGIC Same bronze, silver and gold logic as the local DuckDB build, in Spark SQL with Delta tables.
# MAGIC Upload the six CSV files from `data/raw/` to a Unity Catalog volume first and set the path below.

# COMMAND ----------
dbutils.widgets.text("raw_path", "/Volumes/workspace/default/raw")
dbutils.widgets.text("schema", "workspace.finance_product")
raw, schema = dbutils.widgets.get("raw_path"), dbutils.widgets.get("schema")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {schema}")
spark.sql(f"USE {schema}")

# COMMAND ----------
# Bronze: raw files as Delta tables.
for name in ["orders", "refunds", "ingredient_costs", "fulfilment_costs", "fx_rates", "gl_revenue"]:
    (spark.read.option("header", True).option("inferSchema", True).csv(f"{raw}/{name}.csv")
         .write.mode("overwrite").saveAsTable(f"bronze_{name}"))

# COMMAND ----------
# MAGIC %sql
# MAGIC CREATE OR REPLACE TABLE silver_orders AS
# MAGIC SELECT o.order_id, o.customer_id, o.market, o.currency,
# MAGIC        CAST(o.delivery_week AS DATE) AS delivery_week,
# MAGIC        date_format(CAST(o.delivery_week AS DATE), 'yyyy-MM') AS delivery_month,
# MAGIC        o.box_type, o.meals,
# MAGIC        CASE WHEN o.currency = 'GBP' THEN fx.gbp_eur ELSE 1.0 END AS fx_rate_eur,
# MAGIC        o.list_price_local, o.discount_local, COALESCE(r.refund_local, 0) AS refund_local
# MAGIC FROM bronze_orders o
# MAGIC LEFT JOIN bronze_refunds r ON r.order_id = o.order_id
# MAGIC LEFT JOIN bronze_fx_rates fx ON CAST(fx.week AS DATE) = CAST(o.delivery_week AS DATE);

# COMMAND ----------
# MAGIC %sql
# MAGIC CREATE OR REPLACE TABLE fct_order_profitability
# MAGIC COMMENT 'One row per delivered box with revenue, cost and contribution margin in EUR. Definitions in metrics.yml'
# MAGIC AS
# MAGIC SELECT o.order_id, o.customer_id, o.market, o.delivery_week, o.delivery_month, o.box_type, o.meals,
# MAGIC        ROUND(o.list_price_local * o.fx_rate_eur, 2) AS gross_revenue_eur,
# MAGIC        ROUND(o.discount_local * o.fx_rate_eur, 2) AS discount_eur,
# MAGIC        ROUND(o.refund_local * o.fx_rate_eur, 2) AS refund_eur,
# MAGIC        ROUND((o.list_price_local - o.discount_local - o.refund_local) * o.fx_rate_eur, 2) AS net_revenue_eur,
# MAGIC        ROUND(o.meals * ic.ingredient_cost_per_meal_eur, 2) AS ingredient_cost_eur,
# MAGIC        fc.fulfilment_cost_per_box_eur AS fulfilment_cost_eur,
# MAGIC        fc.fulfilment_cost_per_box_eur IS NULL AS is_fulfilment_cost_missing
# MAGIC FROM silver_orders o
# MAGIC LEFT JOIN bronze_ingredient_costs ic ON CAST(ic.delivery_week AS DATE) = o.delivery_week AND ic.box_type = o.box_type
# MAGIC LEFT JOIN bronze_fulfilment_costs fc ON CAST(fc.delivery_week AS DATE) = o.delivery_week AND fc.market = o.market;

# COMMAND ----------
# MAGIC %sql
# MAGIC CREATE OR REPLACE TABLE mart_market_week_pnl COMMENT 'Weekly P&L per market. CM1 = net revenue - ingredients, CM2 = CM1 - fulfilment' AS
# MAGIC SELECT market, delivery_week, COUNT(*) AS boxes,
# MAGIC        SUM(net_revenue_eur) AS net_revenue_eur,
# MAGIC        SUM(net_revenue_eur - ingredient_cost_eur) AS cm1_eur,
# MAGIC        SUM(net_revenue_eur - ingredient_cost_eur - fulfilment_cost_eur) AS cm2_eur,
# MAGIC        ROUND(SUM(net_revenue_eur - ingredient_cost_eur - fulfilment_cost_eur) / SUM(net_revenue_eur), 4) AS cm2_margin,
# MAGIC        BOOL_OR(is_fulfilment_cost_missing) AS has_missing_cost
# MAGIC FROM fct_order_profitability GROUP BY market, delivery_week;

# COMMAND ----------
# MAGIC %sql
# MAGIC CREATE OR REPLACE TABLE recon_revenue_vs_ledger AS
# MAGIC WITH p AS (SELECT delivery_month AS month, market, ROUND(SUM(net_revenue_eur), 2) AS product_net_revenue_eur
# MAGIC            FROM fct_order_profitability GROUP BY 1, 2)
# MAGIC SELECT p.*, g.gl_net_revenue_eur,
# MAGIC        ROUND(p.product_net_revenue_eur - g.gl_net_revenue_eur, 2) AS diff_eur,
# MAGIC        ABS((p.product_net_revenue_eur - g.gl_net_revenue_eur) / g.gl_net_revenue_eur) <= 0.001 AS is_reconciled
# MAGIC FROM p JOIN bronze_gl_revenue g ON CAST(g.month AS STRING) = p.month AND g.market = p.market;

# COMMAND ----------
# Data-quality gate: stop the job if a core check fails (missing cost is reported, not fatal).
fails = spark.sql("""SELECT
  (SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM fct_order_profitability) AS dup_orders,
  (SELECT COUNT(*) FROM silver_orders WHERE fx_rate_eur IS NULL) AS missing_fx,
  (SELECT COUNT(*) FROM recon_revenue_vs_ledger WHERE NOT is_reconciled) AS recon_breaks,
  (SELECT COUNT(*) FROM fct_order_profitability WHERE is_fulfilment_cost_missing) AS missing_cost_rows""").first()
print(fails)
assert fails.dup_orders == 0 and fails.missing_fx == 0, "core data-quality check failed"
