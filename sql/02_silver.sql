-- Silver: typed, one row per order, all money in EUR with the weekly FX rate.
CREATE OR REPLACE TABLE silver_orders AS
SELECT
    o.order_id,
    o.customer_id,
    o.market,
    o.currency,
    CAST(o.delivery_week AS DATE)                              AS delivery_week,
    strftime(CAST(o.delivery_week AS DATE), '%Y-%m')           AS delivery_month,
    o.box_type,
    o.meals,
    CASE WHEN o.currency = 'GBP' THEN fx.gbp_eur ELSE 1.0 END  AS fx_rate_eur,
    o.list_price_local,
    o.discount_local,
    COALESCE(r.refund_local, 0)                                AS refund_local
FROM bronze_orders o
LEFT JOIN bronze_refunds  r  ON r.order_id = o.order_id
LEFT JOIN bronze_fx_rates fx ON CAST(fx.week AS DATE) = CAST(o.delivery_week AS DATE);

CREATE OR REPLACE TABLE silver_ingredient_costs AS
SELECT CAST(delivery_week AS DATE) AS delivery_week, box_type, ingredient_cost_per_meal_eur
FROM bronze_ingredient_costs;

CREATE OR REPLACE TABLE silver_fulfilment_costs AS
SELECT CAST(delivery_week AS DATE) AS delivery_week, market, fulfilment_cost_per_box_eur
FROM bronze_fulfilment_costs;
