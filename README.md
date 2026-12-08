# Finance data product: revenue, cost and profitability for a meal-kit business

A small, tested finance data product on **simulated data** for a fictional meal-kit subscription business
(4 markets, 25 weeks, 534,758 orders, EUR and GBP). Built to practise the work a finance data products
team does, turning orders, refunds, costs and FX into trusted revenue and margin figures that tie to the ledger.

Built in December 2026. The data is simulated. It is a practice project, not a real company's numbers.

## What it does

| Layer | Tables | Purpose |
|---|---|---|
| Bronze | `bronze_*` | Raw files as delivered |
| Silver | `silver_orders`, `silver_*_costs` | Typed, one row per order, weekly FX rate attached |
| Gold | `fct_order_profitability` | One row per box with gross, discount, refund, net revenue, ingredient and fulfilment cost |
| Gold | `mart_market_week_pnl` | Weekly P&L per market with CM1, CM2 and CM2 margin, flags weeks with missing cost |
| Gold | `recon_revenue_vs_ledger` | Monthly net revenue per market next to the finance ledger, 0.1% tolerance |

Metric definitions are in `metrics.yml`, one definition per metric, shared by the tables, the charts and the Genie instructions.

## What the checks found

Three problems are planted in the raw data. The pipeline finds all three and shows the cause.

1. **NL, March 2026, net revenue 1.7% above the ledger.** The refund share drops from about 1.7% to 0% that month, so the order-system refund export is missing March.
2. **UK, February 2026, 1.5% below the ledger.** The rate implied by the ledger (1.1907) differs from the weekly rates the product uses (1.1731), so the ledger used a month-end rate.
3. **DE, week of 30 March 2026, 9,597 boxes without fulfilment cost.** The vendor cost file is missing. The week is flagged and left out of margin reporting instead of showing a margin that is too high.

The other 22 market-months tie to the ledger within 0.1%. Results in `RESULTS.md`, charts in `output/`.

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install duckdb pandas numpy matplotlib pytest tabulate
.venv/bin/python generate_data.py   # simulated raw data in data/raw/
.venv/bin/python pipeline.py        # builds bronze, silver, gold, runs checks, writes RESULTS.md and charts
.venv/bin/python -m pytest -q       # 5 tests, incl. "reconciliation finds exactly the planted breaks"
```

## Databricks version

`databricks/finance_data_product.py` is the same logic as a Databricks notebook (Spark SQL, Delta tables,
a data-quality gate that stops the job). `databricks/lakeview_dashboard.md` and `databricks/genie_space.md`
describe the AI/BI dashboard and the Genie space with its instructions and test questions.
To run it, import the notebook into Databricks Free Edition, upload `data/raw/*.csv` to a volume and run all cells.

## Stack

Python, DuckDB SQL, pandas, pytest, matplotlib. Databricks notebook in Spark SQL.
