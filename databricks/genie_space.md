# Genie space set-up (Databricks AI/BI)

Tables: `fct_order_profitability`, `mart_market_week_pnl`, `recon_revenue_vs_ledger`.

General instructions to paste into the space:
- Net revenue means `net_revenue_eur` (gross minus discount minus refund, in EUR). Never use gross revenue when someone asks for revenue.
- CM2 margin is `SUM(cm2_eur) / SUM(net_revenue_eur)`. Leave out rows where `has_missing_cost` is true and say that you did.
- GBP is already converted with the weekly rate. Do not convert again.
- A month is "closed" only when `recon_revenue_vs_ledger.is_reconciled` is true for that market.

Sample questions to test the space:
1. What was CM2 margin by market in Q1 2026?
2. Which market and month do not tie to the ledger, and by how much?
3. How did the refund share of revenue in the Netherlands change by month?
4. Which weeks are missing fulfilment cost?
