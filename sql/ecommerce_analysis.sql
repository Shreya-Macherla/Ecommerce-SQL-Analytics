-- ============================================================
-- E-Commerce Analytics — Olist Brazilian Dataset
-- Tables: orders, order_items, customers, products,
--         order_reviews, order_payments, sellers, geolocation
-- Dataset: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
--
-- order_reviews is (at most) 1 row per order_id, but order_items is N rows
-- per order_id. Joining order_items directly to order_reviews repeats each
-- review once per item in that order, which silently weights any
-- AVG(review_score)/COUNT(*) over the join toward multi-item orders. Every
-- query below that needs a review score joins order_review_per_order
-- instead, which collapses reviews to one row per order_id first — see
-- .claude/skills/order-items-join-fanout/SKILL.md for the full writeup.
-- ============================================================

-- 1. Business health KPIs — single-row scorecard
WITH order_review_per_order AS (
    SELECT order_id, AVG(review_score) AS review_score
    FROM order_reviews
    GROUP BY order_id
)
SELECT
    COUNT(DISTINCT o.order_id)                              AS total_orders,
    COUNT(DISTINCT o.customer_id)                           AS total_customers,
    ROUND(SUM(oi.price + oi.freight_value), 2)              AS gross_revenue,
    ROUND(AVG(oi.price + oi.freight_value), 2)              AS avg_order_value,
    ROUND(SUM(oi.price + oi.freight_value)
          / COUNT(DISTINCT o.customer_id), 2)               AS revenue_per_customer,
    ROUND(AVG(r.review_score), 2)                           AS avg_review_score
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
LEFT JOIN order_review_per_order r ON o.order_id = r.order_id
WHERE o.order_status = 'delivered';


-- 2. Monthly revenue trend with month-over-month growth
WITH monthly AS (
    SELECT
        DATE_TRUNC('month', o.order_purchase_timestamp)     AS month,
        ROUND(SUM(oi.price + oi.freight_value), 2)          AS revenue,
        COUNT(DISTINCT o.customer_id)                        AS active_customers
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY month
)
SELECT
    month,
    revenue,
    active_customers,
    LAG(revenue) OVER (ORDER BY month)                      AS prev_revenue,
    ROUND(
        100.0 * (revenue - LAG(revenue) OVER (ORDER BY month))
        / NULLIF(LAG(revenue) OVER (ORDER BY month), 0), 1
    )                                                        AS mom_growth_pct
FROM monthly
ORDER BY month;


-- 3. Customer LTV cohort analysis
WITH first_order AS (
    SELECT
        c.customer_unique_id,
        MIN(DATE_TRUNC('month', o.order_purchase_timestamp)) AS cohort_month
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    GROUP BY c.customer_unique_id
),
revenue_by_customer AS (
    SELECT
        c.customer_unique_id,
        ROUND(SUM(oi.price + oi.freight_value), 2)           AS lifetime_value
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
)
SELECT
    f.cohort_month,
    COUNT(DISTINCT f.customer_unique_id)                     AS cohort_size,
    ROUND(AVG(r.lifetime_value), 2)                          AS avg_ltv,
    ROUND(SUM(r.lifetime_value), 2)                          AS total_cohort_revenue
FROM first_order f
JOIN revenue_by_customer r ON f.customer_unique_id = r.customer_unique_id
GROUP BY f.cohort_month
ORDER BY f.cohort_month;


-- 4. Product category performance (top 15 by revenue)
WITH order_review_per_order AS (
    SELECT order_id, AVG(review_score) AS review_score
    FROM order_reviews
    GROUP BY order_id
)
SELECT
    COALESCE(p.product_category_name_english, 'Unknown')    AS category,
    COUNT(DISTINCT oi.order_id)                              AS orders,
    SUM(oi.quantity)                                         AS units_sold,
    ROUND(SUM(oi.price), 2)                                  AS revenue,
    ROUND(AVG(r.review_score), 2)                            AS avg_rating,
    COUNT(DISTINCT oi.seller_id)                             AS active_sellers
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
LEFT JOIN order_review_per_order r ON oi.order_id = r.order_id
GROUP BY category
ORDER BY revenue DESC
LIMIT 15;


-- 5. Delivery performance vs customer satisfaction
SELECT
    CASE
        WHEN delivered_days <= estimated_days - 2 THEN 'Early (2+ days ahead)'
        WHEN delivered_days <= estimated_days     THEN 'On time'
        WHEN delivered_days <= estimated_days + 3 THEN 'Slightly late (1-3 days)'
        ELSE 'Late (3+ days)'
    END                                                      AS delivery_status,
    COUNT(*)                                                 AS order_count,
    ROUND(AVG(review_score), 2)                              AS avg_satisfaction,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)       AS pct_of_orders
FROM (
    SELECT
        o.order_id,
        DATEDIFF(o.order_delivered_customer_date,
                 o.order_purchase_timestamp)                 AS delivered_days,
        DATEDIFF(o.order_estimated_delivery_date,
                 o.order_purchase_timestamp)                 AS estimated_days,
        r.review_score
    FROM orders o
    JOIN order_reviews r ON o.order_id = r.order_id
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
) delivery_data
GROUP BY delivery_status
ORDER BY avg_satisfaction DESC;


-- 6. Customer repeat purchase rate and retention
WITH purchase_counts AS (
    SELECT
        c.customer_unique_id,
        COUNT(DISTINCT o.order_id)                           AS total_orders
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    GROUP BY c.customer_unique_id
)
SELECT
    SUM(CASE WHEN total_orders > 1 THEN 1 ELSE 0 END)       AS repeat_buyers,
    SUM(CASE WHEN total_orders = 1 THEN 1 ELSE 0 END)        AS one_time_buyers,
    COUNT(*)                                                  AS total_customers,
    ROUND(100.0 * SUM(CASE WHEN total_orders > 1 THEN 1 ELSE 0 END)
          / COUNT(*), 2)                                     AS repeat_rate_pct,
    ROUND(AVG(total_orders), 2)                               AS avg_orders_per_customer
FROM purchase_counts;


-- 7. Seller performance ranking (top 20 by revenue)
WITH order_review_per_order AS (
    SELECT order_id, AVG(review_score) AS review_score
    FROM order_reviews
    GROUP BY order_id
)
SELECT
    s.seller_id,
    s.seller_city,
    s.seller_state,
    COUNT(DISTINCT oi.order_id)                              AS total_orders,
    ROUND(SUM(oi.price), 2)                                  AS total_revenue,
    ROUND(AVG(r.review_score), 2)                            AS avg_rating,
    RANK() OVER (ORDER BY SUM(oi.price) DESC)                AS revenue_rank
FROM order_items oi
JOIN sellers s ON oi.seller_id = s.seller_id
LEFT JOIN order_review_per_order r ON oi.order_id = r.order_id
GROUP BY s.seller_id, s.seller_city, s.seller_state
ORDER BY revenue_rank
LIMIT 20;


-- 8. Payment method mix and value
SELECT
    payment_type,
    COUNT(DISTINCT order_id)                                 AS order_count,
    ROUND(100.0 * COUNT(DISTINCT order_id)
          / SUM(COUNT(DISTINCT order_id)) OVER (), 1)        AS pct_of_orders,
    ROUND(AVG(payment_value), 2)                             AS avg_payment,
    ROUND(SUM(payment_value), 2)                             AS total_value,
    MAX(payment_installments)                                AS max_installments
FROM order_payments
GROUP BY payment_type
ORDER BY order_count DESC;


-- 9. Geographic revenue distribution (top cities)
WITH order_review_per_order AS (
    SELECT order_id, AVG(review_score) AS review_score
    FROM order_reviews
    GROUP BY order_id
)
SELECT
    c.customer_state                                         AS state,
    c.customer_city                                          AS city,
    COUNT(DISTINCT o.order_id)                               AS orders,
    ROUND(SUM(oi.price + oi.freight_value), 2)               AS revenue,
    ROUND(AVG(r.review_score), 2)                            AS avg_rating
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
JOIN order_items oi ON o.order_id = oi.order_id
LEFT JOIN order_review_per_order r ON o.order_id = r.order_id
WHERE o.order_status = 'delivered'
GROUP BY state, city
ORDER BY revenue DESC
LIMIT 20;


-- 10. NPS proxy by product category (promoters ≥4, detractors ≤2)
-- Reviews are collapsed to 1 row per order_id first (order_review_per_order)
-- so a multi-item order's single review counts once per distinct category
-- in that order, not once per line item within a category.
WITH order_review_per_order AS (
    SELECT order_id, AVG(review_score) AS review_score
    FROM order_reviews
    GROUP BY order_id
),
category_reviews AS (
    SELECT DISTINCT
        COALESCE(p.product_category_name_english, 'Unknown') AS category,
        oi.order_id,
        r.review_score
    FROM order_items oi
    JOIN products p ON oi.product_id = p.product_id
    JOIN order_review_per_order r ON oi.order_id = r.order_id
)
SELECT
    category,
    COUNT(*)                                                  AS total_reviews,
    SUM(CASE WHEN review_score >= 4 THEN 1 ELSE 0 END)        AS promoters,
    SUM(CASE WHEN review_score = 3  THEN 1 ELSE 0 END)        AS passives,
    SUM(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END)        AS detractors,
    ROUND(
        100.0 * (
            SUM(CASE WHEN review_score >= 4 THEN 1 ELSE 0 END) -
            SUM(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END)
        ) / NULLIF(COUNT(*), 0), 1
    )                                                          AS nps_proxy
FROM category_reviews
GROUP BY category
HAVING COUNT(*) > 100
ORDER BY nps_proxy DESC;
