-- Gold: the finance data product. Metric definitions live in metrics.yml.

-- One row per order with revenue, cost and contribution margin in EUR.
CREATE OR REPLACE TABLE fct_order_profitability AS
SELECT
    o.order_id,
    o.customer_id,
    o.market,
    o.delivery_week,
    o.delivery_month,
    o.box_type,
    o.meals,
    ROUND(o.list_price_local * o.fx_rate_eur, 2)                                        AS gross_revenue_eur,
    ROUND(o.discount_local   * o.fx_rate_eur, 2)                                        AS discount_eur,
    ROUND(o.refund_local     * o.fx_rate_eur, 2)                                        AS refund_eur,
    ROUND((o.list_price_local - o.discount_local - o.refund_local) * o.fx_rate_eur, 2)  AS net_revenue_eur,
    ROUND(o.meals * ic.ingredient_cost_per_meal_eur, 2)                                 AS ingredient_cost_eur,
    fc.fulfilment_cost_per_box_eur                                                      AS fulfilment_cost_eur,
    fc.fulfilment_cost_per_box_eur IS NULL                                              AS is_fulfilment_cost_missing
FROM silver_orders o
LEFT JOIN silver_ingredient_costs ic ON ic.delivery_week = o.delivery_week AND ic.box_type = o.box_type
LEFT JOIN silver_fulfilment_costs fc ON fc.delivery_week = o.delivery_week AND fc.market = o.market;

-- Weekly P&L per market. CM1 = net revenue - ingredients. CM2 = CM1 - fulfilment.
CREATE OR REPLACE TABLE mart_market_week_pnl AS
SELECT
    market,
    delivery_week,
    COUNT(*)                                             AS boxes,
    SUM(gross_revenue_eur)                               AS gross_revenue_eur,
    SUM(discount_eur)                                    AS discount_eur,
    SUM(refund_eur)                                      AS refund_eur,
    SUM(net_revenue_eur)                                 AS net_revenue_eur,
    SUM(ingredient_cost_eur)                             AS ingredient_cost_eur,
    SUM(fulfilment_cost_eur)                             AS fulfilment_cost_eur,
    SUM(net_revenue_eur - ingredient_cost_eur)           AS cm1_eur,
    SUM(net_revenue_eur - ingredient_cost_eur - fulfilment_cost_eur) AS cm2_eur,
    ROUND(SUM(net_revenue_eur - ingredient_cost_eur - fulfilment_cost_eur) / NULLIF(SUM(net_revenue_eur), 0), 4) AS cm2_margin,
    BOOL_OR(is_fulfilment_cost_missing)                  AS has_missing_cost
FROM fct_order_profitability
GROUP BY market, delivery_week;

-- Monthly revenue next to the finance ledger, for reconciliation.
CREATE OR REPLACE TABLE recon_revenue_vs_ledger AS
WITH product AS (
    SELECT delivery_month AS month, market, ROUND(SUM(net_revenue_eur), 2) AS product_net_revenue_eur
    FROM fct_order_profitability GROUP BY 1, 2
)
SELECT
    p.month, p.market, p.product_net_revenue_eur, g.gl_net_revenue_eur,
    ROUND(p.product_net_revenue_eur - g.gl_net_revenue_eur, 2)                        AS diff_eur,
    ROUND((p.product_net_revenue_eur - g.gl_net_revenue_eur) / g.gl_net_revenue_eur, 5) AS diff_pct,
    ABS((p.product_net_revenue_eur - g.gl_net_revenue_eur) / g.gl_net_revenue_eur) <= 0.001 AS is_reconciled
FROM product p
JOIN bronze_gl_revenue g ON CAST(g.month AS VARCHAR) = p.month AND g.market = p.market;
