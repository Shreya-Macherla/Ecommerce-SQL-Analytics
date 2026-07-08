---
name: order-items-join-fanout
description: Load when writing or reviewing any query in sql/ecommerce_analysis.sql (or a new query against this schema) that joins order_items to order_reviews, or that computes SUM/AVG/COUNT across a multi-item order alongside a per-order table. Trigger on keywords — order_items, order_reviews, review_score, revenue, fan-out, double count.
---

# order_items × order_reviews joins silently multiply, weighting averages by item count

`orders`/`order_items` is one-to-many (an order with 3 sarees has 3 `order_items` rows).
`order_reviews` is (typically) one row per `order_id`. Joining `order_items` to `order_reviews`
therefore repeats each review once per item in that order — every query in this file that does
this join computes numbers that are silently weighted toward multi-item orders, not per-order or
per-review numbers.

## This was already found and fixed once — don't reintroduce it

Queries 1, 4, 7, 9, and 10 in `ecommerce_analysis.sql` used to join an item-level table
(`order_items`, `sellers` via `order_items`) directly to `order_reviews` and then aggregate
`AVG(r.review_score)` or count rows — every one of those queries silently weighted its review
numbers toward multi-item orders. All five have since been fixed to pre-aggregate reviews to one
row per `order_id` (via an `order_review_per_order` CTE) before joining. If you're re-adding or
rewriting any of these queries, keep that CTE — don't join `order_items` straight to
`order_reviews` again.

## How to fix a query with this shape

Aggregate the review at the order grain *before* joining to item-level data, so each review
counts once regardless of how many items were in that order:

```sql
WITH order_review AS (
    SELECT order_id, AVG(review_score) AS review_score   -- collapses to 1 row per order
    FROM order_reviews
    GROUP BY order_id
)
SELECT ...
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
LEFT JOIN order_review r ON o.order_id = r.order_id
...
```

Revenue sums (`SUM(oi.price + oi.freight_value)`) are **not** affected by this specific fan-out
as long as `order_reviews` has at most one row per `order_id` in the real Olist data — but verify
that assumption before trusting any `SUM` in a query that also joins `order_reviews`; if it ever
has duplicates per order, revenue sums fan out too.

## Before adding a new query against this schema

Ask: for every table I'm joining, is it 1 row per `order_id`, or N rows per `order_id`? If two
tables in the same query are both "N rows per order" (like `order_items` and any
future-added order-level detail table), any aggregate that spans both is suspect unless one side
is pre-collapsed to 1 row per order first.

## When NOT to use this skill

For queries that only touch `order_items` (revenue, product, seller metrics) without joining
`order_reviews`, this doesn't apply — those aggregates are correct as written.
