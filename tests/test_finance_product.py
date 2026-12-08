"""Run with: .venv/bin/python -m pytest -q (after generate_data.py)."""
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import pipeline  # noqa: E402


@pytest.fixture(scope="module")
def con():
    import os
    os.chdir(ROOT)
    c = duckdb.connect()
    pipeline.build(c)
    return c


def test_core_checks_pass(con):
    checks = pipeline.run_checks(con)
    expected_failures = {"every order has fulfilment cost"}  # planted: DE 2026-W14 cost file missing
    assert {k for k, v in checks.items() if v} == expected_failures


def test_missing_cost_is_only_de_week_14(con):
    rows = con.execute("SELECT DISTINCT market, delivery_week FROM fct_order_profitability WHERE is_fulfilment_cost_missing").fetchall()
    assert [(m, str(w)) for m, w in rows] == [("DE", "2026-03-30")]


def test_reconciliation_finds_exactly_the_planted_breaks(con):
    breaks = con.execute("SELECT month, market FROM recon_revenue_vs_ledger WHERE NOT is_reconciled ORDER BY 1, 2").fetchall()
    assert breaks == [("2026-02", "UK"), ("2026-03", "NL")]


def test_all_other_months_tie_to_ledger(con):
    n = con.execute("SELECT COUNT(*) FROM recon_revenue_vs_ledger WHERE is_reconciled").fetchone()[0]
    assert n == 22


def test_margin_hierarchy(con):
    bad = con.execute("SELECT COUNT(*) FROM mart_market_week_pnl WHERE NOT has_missing_cost AND NOT (net_revenue_eur >= cm1_eur AND cm1_eur >= cm2_eur)").fetchone()[0]
    assert bad == 0
