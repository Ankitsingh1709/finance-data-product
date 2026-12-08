# Lakeview dashboard (Databricks AI/BI) spec

Page 1, Profitability. Filters market and delivery_week.
- Counter tiles: net revenue, CM1, CM2, CM2 margin (weeks with complete cost only).
- Line chart: cm2_margin by delivery_week, one line per market (`mart_market_week_pnl`).
- Bar chart: revenue bridge gross -> discount -> refund -> net (`fct_order_profitability`).

Page 2, Data trust.
- Table: `recon_revenue_vs_ledger`, red when `is_reconciled` is false.
- Table: weeks with `has_missing_cost`.
