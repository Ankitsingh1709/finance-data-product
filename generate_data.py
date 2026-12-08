"""Simulated raw data for a meal-kit subscription business (fictional, no real company).

Writes CSV files to data/raw/. Three known problems are planted on purpose so the
reconciliation step has something real to find:
  1. NL, March: refunds booked in the ledger but missing from the order system export.
  2. UK, February: the ledger converts GBP with the month-end rate instead of the weekly rate.
  3. DE, week 2026-W14: the fulfilment cost file is missing (late vendor invoice).
"""
from pathlib import Path

import numpy as np
import pandas as pd

RNG = np.random.default_rng(42)
RAW = Path(__file__).parent / "data" / "raw"

MARKETS = {"DE": "EUR", "NL": "EUR", "AT": "EUR", "UK": "GBP"}
BOXES = {"2p3m": (2, 3, 59.0), "2p4m": (2, 4, 74.0), "4p3m": (4, 3, 99.0), "4p4m": (4, 4, 125.0)}
WEEKS = pd.date_range("2026-01-05", "2026-06-22", freq="W-MON")  # Mondays, 25 weeks


def orders() -> pd.DataFrame:
    rows = []
    oid = 0
    for market, cur in MARKETS.items():
        base = {"DE": 9000, "NL": 4000, "AT": 2500, "UK": 6000}[market]
        for wk in WEEKS:
            n = int(base * RNG.uniform(0.9, 1.1))
            box = RNG.choice(list(BOXES), n, p=[0.35, 0.25, 0.25, 0.15])
            price = np.array([BOXES[b][2] for b in box]) * (0.86 if cur == "GBP" else 1.0)
            disc = np.where(RNG.random(n) < 0.22, price * RNG.choice([0.2, 0.3, 0.5], n), 0.0)
            for i in range(n):
                oid += 1
                rows.append((f"O{oid:08d}", f"C{RNG.integers(1, 60000):06d}", market, cur,
                             wk.date(), box[i], BOXES[box[i]][0] * BOXES[box[i]][1],
                             round(price[i], 2), round(disc[i], 2)))
    return pd.DataFrame(rows, columns=["order_id", "customer_id", "market", "currency", "delivery_week",
                                       "box_type", "meals", "list_price_local", "discount_local"])


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    o = orders()

    # Refunds: about 3% of orders, partial or full.
    r = o.sample(frac=0.03, random_state=1)[["order_id", "market", "delivery_week", "list_price_local", "discount_local"]]
    r["refund_local"] = ((r.list_price_local - r.discount_local) * RNG.choice([0.25, 0.5, 1.0], len(r))).round(2)
    refunds = r[["order_id", "refund_local"]].copy()

    # Planted problem 1: NL March refunds missing from the order-system export.
    nl_march = o[(o.market == "NL") & (pd.to_datetime(o.delivery_week).dt.month == 3)].order_id
    refunds_export = refunds[~refunds.order_id.isin(nl_march)]

    # Ingredient cost per meal by box type and week (EUR).
    cogs = pd.DataFrame([(wk.date(), b, round(RNG.uniform(4.6, 5.4) * (0.92 if BOXES[b][0] == 4 else 1.0), 2))
                         for wk in WEEKS for b in BOXES], columns=["delivery_week", "box_type", "ingredient_cost_per_meal_eur"])

    # Fulfilment cost per box by market and week (EUR). Planted problem 3: DE W14 missing.
    ful = pd.DataFrame([(wk.date(), m, round(RNG.uniform(7.5, 9.5) + (1.5 if m == "UK" else 0), 2))
                        for wk in WEEKS for m in MARKETS], columns=["delivery_week", "market", "fulfilment_cost_per_box_eur"])
    ful = ful[~((ful.market == "DE") & (pd.to_datetime(ful.delivery_week) == pd.Timestamp("2026-03-30")))]

    # Weekly FX (GBP to EUR) plus month-end rates.
    fx = pd.DataFrame({"week": [w.date() for w in WEEKS], "gbp_eur": np.round(1.17 + RNG.normal(0, 0.01, len(WEEKS)).cumsum() / 5, 4)})
    fx_month_end = fx.assign(month=pd.to_datetime(fx.week).dt.to_period("M")).groupby("month").gbp_eur.mean()
    fx_month_end[pd.Period("2026-02")] = round(fx_month_end[pd.Period("2026-02")] * 1.015, 4)  # month-end spike in February

    # Finance ledger: monthly net revenue per market in EUR, built from the true data.
    t = o.merge(refunds, on="order_id", how="left").fillna({"refund_local": 0})
    t = t.merge(fx, left_on="delivery_week", right_on="week", how="left")
    t["rate"] = np.where(t.currency == "GBP", t.gbp_eur, 1.0)
    t["month"] = pd.to_datetime(t.delivery_week).dt.to_period("M")
    # Planted problem 2: ledger uses the month-end rate for UK in February.
    feb_uk = (t.market == "UK") & (t.month == pd.Period("2026-02"))
    t.loc[feb_uk, "rate"] = fx_month_end[pd.Period("2026-02")]
    t["net_eur"] = (t.list_price_local - t.discount_local - t.refund_local) * t.rate
    ledger = t.groupby(["month", "market"]).net_eur.sum().round(2).reset_index()
    ledger["month"] = ledger.month.astype(str)
    ledger = ledger.rename(columns={"net_eur": "gl_net_revenue_eur"})

    o.to_csv(RAW / "orders.csv", index=False)
    refunds_export.to_csv(RAW / "refunds.csv", index=False)
    cogs.to_csv(RAW / "ingredient_costs.csv", index=False)
    ful.to_csv(RAW / "fulfilment_costs.csv", index=False)
    fx.to_csv(RAW / "fx_rates.csv", index=False)
    ledger.to_csv(RAW / "gl_revenue.csv", index=False)
    print(f"orders {len(o):,}  refunds {len(refunds_export):,}  ledger rows {len(ledger)}")


if __name__ == "__main__":
    main()
