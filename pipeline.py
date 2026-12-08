"""Builds the finance data product (bronze -> silver -> gold) in DuckDB, runs the
data-quality checks and the revenue reconciliation, and writes charts and RESULTS.md."""
from pathlib import Path

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).parent
DB = HERE / "output" / "finance.duckdb"

# Each check returns the number of failing rows. 0 = pass.
CHECKS = {
    "order_id is unique":                 "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM fct_order_profitability",
    "no null net revenue":                "SELECT COUNT(*) FROM fct_order_profitability WHERE net_revenue_eur IS NULL",
    "net = gross - discount - refund":    "SELECT COUNT(*) FROM fct_order_profitability WHERE ABS(net_revenue_eur - (gross_revenue_eur - discount_eur - refund_eur)) > 0.02",
    "refund never above paid amount":     "SELECT COUNT(*) FROM silver_orders WHERE refund_local > list_price_local - discount_local + 0.005",
    "every order has an FX rate":         "SELECT COUNT(*) FROM silver_orders WHERE fx_rate_eur IS NULL",
    "every order has ingredient cost":    "SELECT COUNT(*) FROM fct_order_profitability WHERE ingredient_cost_eur IS NULL",
    "every order has fulfilment cost":    "SELECT COUNT(*) FROM fct_order_profitability WHERE is_fulfilment_cost_missing",
    "weekly mart ties to order fact":     "SELECT COUNT(*) FROM (SELECT ROUND((SELECT SUM(net_revenue_eur) FROM mart_market_week_pnl) - (SELECT SUM(net_revenue_eur) FROM fct_order_profitability), 2) AS d) WHERE ABS(d) > 0.05",
}


def build(con: duckdb.DuckDBPyConnection) -> None:
    for f in sorted((HERE / "sql").glob("*.sql")):
        con.execute(f.read_text())


def run_checks(con) -> dict:
    return {name: con.execute(sql).fetchone()[0] for name, sql in CHECKS.items()}


def charts(con) -> None:
    pnl = con.execute("SELECT market, delivery_week, cm2_margin FROM mart_market_week_pnl WHERE NOT has_missing_cost ORDER BY 2").df()
    fig, ax = plt.subplots(figsize=(9, 4))
    for m, g in pnl.groupby("market"):
        ax.plot(g.delivery_week, g.cm2_margin * 100, label=m)
    ax.set_ylabel("CM2 margin, %")
    ax.set_title("Contribution margin after fulfilment by market and week")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(HERE / "output" / "cm2_margin_by_market.png", dpi=120)

    rec = con.execute("SELECT month || ' ' || market AS k, diff_pct * 100 AS d, is_reconciled FROM recon_revenue_vs_ledger ORDER BY month, market").df()
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(rec.k, rec.d, color=["#2a9d8f" if ok else "#e76f51" for ok in rec.is_reconciled])
    ax.axhline(0.1, ls=":", c="grey"); ax.axhline(-0.1, ls=":", c="grey")
    ax.set_ylabel("Data product minus ledger, %")
    ax.set_title("Revenue reconciliation (red = outside 0.1% tolerance)")
    ax.tick_params(axis="x", rotation=90, labelsize=7)
    fig.tight_layout()
    fig.savefig(HERE / "output" / "reconciliation.png", dpi=120)


def main() -> None:
    DB.parent.mkdir(exist_ok=True)
    con = duckdb.connect(str(DB))
    build(con)
    checks = run_checks(con)
    breaks = con.execute("SELECT month, market, product_net_revenue_eur, gl_net_revenue_eur, diff_eur, diff_pct FROM recon_revenue_vs_ledger WHERE NOT is_reconciled ORDER BY month, market").df()
    total = con.execute("SELECT COUNT(*), SUM(net_revenue_eur), SUM(cm2_eur) / SUM(net_revenue_eur) FROM mart_market_week_pnl WHERE NOT has_missing_cost").fetchone()
    refund_rate = con.execute("""SELECT market, delivery_month, ROUND(100.0 * SUM(refund_eur) / SUM(gross_revenue_eur - discount_eur), 2) AS refund_pct
        FROM fct_order_profitability GROUP BY 1, 2 HAVING market = 'NL' ORDER BY 2""").df()
    implied_fx = con.execute("""SELECT r.month, ROUND(AVG(o.fx_rate_eur), 4) AS weekly_rate_used,
        ROUND(r.gl_net_revenue_eur / SUM((o.list_price_local - o.discount_local - o.refund_local)), 4) AS rate_implied_by_ledger
        FROM silver_orders o JOIN recon_revenue_vs_ledger r ON r.month = o.delivery_month AND r.market = o.market
        WHERE o.market = 'UK' GROUP BY r.month, r.gl_net_revenue_eur ORDER BY 1""").df()
    charts(con)

    lines = ["# Results", "", f"Orders: {con.execute('SELECT COUNT(*) FROM fct_order_profitability').fetchone()[0]:,}. "
             f"Net revenue (weeks with complete cost): EUR {total[1]:,.0f}. CM2 margin {total[2]:.1%}.", "",
             "## Data-quality checks (failing rows, 0 = pass)", ""]
    lines += [f"- {'PASS' if v == 0 else 'FAIL'} {k}: {v:,}" for k, v in checks.items()]
    lines += ["", "## Reconciliation breaks against the ledger (tolerance 0.1%)", "", breaks.to_markdown(index=False, floatfmt=",.4f") if len(breaks) else "None."]
    lines += ["", "## Root cause, NL refund rate by month (March has no refunds in the export)", "", refund_rate.to_markdown(index=False)]
    lines += ["", "## Root cause, UK rate used by the product vs the rate implied by the ledger", "", implied_fx.to_markdown(index=False)]
    (HERE / "RESULTS.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
