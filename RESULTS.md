# Results

Orders: 534,758. Net revenue (weeks with complete cost): EUR 39,602,412. CM2 margin 28.3%.

## Data-quality checks (failing rows, 0 = pass)

- PASS order_id is unique: 0
- PASS no null net revenue: 0
- PASS net = gross - discount - refund: 0
- PASS refund never above paid amount: 0
- PASS every order has an FX rate: 0
- PASS every order has ingredient cost: 0
- FAIL every order has fulfilment cost: 9,597
- PASS weekly mart ties to order fact: 0

## Reconciliation breaks against the ledger (tolerance 0.1%)

| month   | market   |   product_net_revenue_eur |   gl_net_revenue_eur |     diff_eur |   diff_pct |
|:--------|:---------|--------------------------:|---------------------:|-------------:|-----------:|
| 2026-02 | UK       |            1,778,690.4400 |       1,805,326.1100 | -26,635.6700 |    -0.0147 |
| 2026-03 | NL       |            1,530,094.8000 |       1,503,881.7600 |  26,213.0400 |     0.0174 |

## Root cause, NL refund rate by month (March has no refunds in the export)

| market   | delivery_month   |   refund_pct |
|:---------|:-----------------|-------------:|
| NL       | 2026-01          |         1.6  |
| NL       | 2026-02          |         1.72 |
| NL       | 2026-03          |         0    |
| NL       | 2026-04          |         1.88 |
| NL       | 2026-05          |         1.75 |
| NL       | 2026-06          |         1.86 |

## Root cause, UK rate used by the product vs the rate implied by the ledger

| month   |   weekly_rate_used |   rate_implied_by_ledger |
|:--------|-------------------:|-------------------------:|
| 2026-01 |             1.1713 |                   1.1713 |
| 2026-02 |             1.1731 |                   1.1907 |
| 2026-03 |             1.1706 |                   1.1706 |
| 2026-04 |             1.1723 |                   1.1723 |
| 2026-05 |             1.1701 |                   1.1701 |
| 2026-06 |             1.1657 |                   1.1657 |
