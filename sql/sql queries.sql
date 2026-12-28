create database ecommerce;
-- TASK 1: Total Revenue, Orders & AOV (KPIs for Dashboard)
SELECT 
  COUNT(DISTINCT o.order_id) as total_orders,
  SUM(oi.price + oi.freight_value) as total_revenue,
  SUM(oi.price + oi.freight_value) / COUNT(DISTINCT o.order_id) as AOV
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
WHERE o.order_status != 'canceled';

-- TASK 2: Monthly Sales Trend (For Line Chart)
SELECT 
  DATE_FORMAT(order_purchase_timestamp, '%Y-%m') as month,
  COUNT(DISTINCT order_id) as orders,
  SUM(delivery_time) / COUNT(*) as avg_delivery_days
FROM orders
WHERE order_status = 'delivered'
GROUP BY month
ORDER BY month;
-- TASK 3: Top 10 Customers by Spending (VIP Customers)
SELECT 
  c.customer_id, c.customer_name, c.customer_city,
  COUNT(DISTINCT o.order_id) as total_orders,
  SUM(oi.price + oi.freight_value) as total_spent
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
JOIN order_items oi ON o.order_id = oi.order_id
GROUP BY c.customer_id, c.customer_name, c.customer_city
ORDER BY total_spent DESC
LIMIT 10;

-- Task 4: Product Category Perfomance

SELECT 
  p.product_category_name,
  COUNT(DISTINCT oi.order_id) as orders,
  SUM(oi.price) as revenue,
  AVG(r.review_score) as avg_rating
FROM products p
JOIN order_items oi ON p.product_id = oi.product_id
LEFT JOIN reviews r ON oi.order_id = r.order_id
GROUP BY p.product_category_name
ORDER BY revenue DESC;

-- TASK 5: Payment Type Analysis

SELECT 
  payment_type,
  COUNT(*) as transaction_count,
  SUM(payment_value) as total_value,
  AVG(payment_value) as avg_ticket
FROM payments
GROUP BY payment_type
ORDER BY total_value DESC;


-- TASK 6: Delivery Performance - Late Delivery Analysis
SELECT 
  c.customer_state,
  COUNT(*) as total_delivered,
  SUM(CASE WHEN o.is_late = 1 THEN 1 ELSE 0 END) as late_deliveries,
  ROUND(SUM(CASE WHEN o.is_late = 1 THEN 1 ELSE 0 END)*100.0 / COUNT(*),2) as late_pct,
  AVG(o.delivery_time) as avg_delivery_time
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
WHERE o.order_status = 'delivered'
GROUP BY c.customer_state
ORDER BY late_pct DESC;

-- Task 7: Top 10 Sellers By Revenue & Performance
SELECT 
  s.seller_id, s.seller_city, s.seller_state,
  COUNT(DISTINCT oi.order_id) as orders_fulfilled,
  SUM(oi.price + oi.freight_value) as total_revenue,
  AVG(oi.price) as avg_product_price
FROM sellers s
JOIN order_items oi ON s.seller_id = oi.seller_id
GROUP BY s.seller_id, s.seller_city, s.seller_state
ORDER BY total_revenue DESC
LIMIT 10;

-- TASK 8: Review Score vs Delivery Time Correlation
SELECT 
  r.review_score,
  COUNT(*) as review_count,
  AVG(o.delivery_time) as avg_delivery_days,
  AVG(o.is_late) as late_rate
FROM reviews r
JOIN orders o ON r.order_id = o.order_id
WHERE r.review_score IS NOT NULL
GROUP BY r.review_score
ORDER BY r.review_score;
-- Task 9: RFM Analysis - Customer Segmentation 
SELECT customer_id,
  DATEDIFF((SELECT MAX(order_purchase_timestamp) FROM orders), MAX(order_purchase_timestamp)) as recency,
  COUNT(DISTINCT order_id) as frequency,
  SUM(order_value) as monetary,
  CASE 
    WHEN COUNT(DISTINCT order_id) >= 5 THEN 'Champion'
    WHEN DATEDIFF((SELECT MAX(order_purchase_timestamp) FROM orders), MAX(order_purchase_timestamp)) <= 30 THEN 'Recent Buyer'
    WHEN COUNT(DISTINCT order_id) = 1 THEN 'One-Time Buyer'
    ELSE 'Regular'
  END as segment
FROM (
  SELECT o.customer_id, o.order_id, o.order_purchase_timestamp, SUM(oi.price) as order_value
  FROM orders o JOIN order_items oi ON o.order_id = oi.order_id
  GROUP BY o.customer_id, o.order_id, o.order_purchase_timestamp
) t
GROUP BY customer_id;
-- Task 10: Top Rank Products by Catergory
SELECT * FROM (
  SELECT 
    p.product_category_name,
    p.product_id,
    SUM(oi.price) as revenue,
    RANK() OVER (PARTITION BY p.product_category_name ORDER BY SUM(oi.price) DESC) as rank_in_category
  FROM products p
  JOIN order_items oi ON p.product_id = oi.product_id
  GROUP BY p.product_category_name, p.product_id
) ranked
WHERE rank_in_category <= 3;

-- TASK 11: Repeat Purchase Rate & Customer Retention
SELECT 
  COUNT(DISTINCT CASE WHEN order_count = 1 THEN customer_id END) as one_time_customers,
  COUNT(DISTINCT CASE WHEN order_count > 1 THEN customer_id END) as repeat_customers,
  ROUND(COUNT(DISTINCT CASE WHEN order_count > 1 THEN customer_id END)*100.0 / COUNT(DISTINCT customer_id),2) as repeat_rate
FROM (
  SELECT customer_id, COUNT(DISTINCT order_id) as order_count
  FROM orders
  GROUP BY customer_id
) t;

-- TASK 12: Order Status Funnel / Cancellation Rate by State
SELECT 
  c.customer_state,
  COUNT(*) as total_orders,
  SUM(CASE WHEN o.order_status = 'delivered' THEN 1 ELSE 0 END) as delivered,
  SUM(CASE WHEN o.order_status = 'canceled' THEN 1 ELSE 0 END) as canceled,
  ROUND(SUM(CASE WHEN o.order_status = 'canceled' THEN 1 ELSE 0 END)*100.0/COUNT(*),2) as cancel_rate
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
GROUP BY c.customer_state
ORDER BY cancel_rate DESC;

-- TASK 13: Average Freight Value & Price by Product Category
SELECT 
  p.product_category_name,
  AVG(oi.freight_value) as avg_freight,
  AVG(oi.price) as avg_price,
  AVG(oi.freight_value)/AVG(oi.price)*100 as freight_pct_of_price
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
GROUP BY p.product_category_name
ORDER BY avg_freight DESC
LIMIT 10;

-- TASK 14: Customer Lifetime Value (CLV) - Top 20
SELECT 
  c.customer_id, c.customer_name, c.customer_city,
  MIN(o.order_purchase_timestamp) as first_order,
  MAX(o.order_purchase_timestamp) as last_order,
  DATEDIFF(MAX(o.order_purchase_timestamp), MIN(o.order_purchase_timestamp)) as customer_lifespan_days,
  COUNT(DISTINCT o.order_id) as total_orders,
  SUM(oi.price + oi.freight_value) as CLV
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
JOIN order_items oi ON o.order_id = oi.order_id
GROUP BY c.customer_id, c.customer_name, c.customer_city
ORDER BY CLV DESC
LIMIT 20;

SQL
USE ecommerce;

-- =====================================================
-- TASK 1: Total Revenue, Orders & AOV (KPIs for Dashboard)
-- =====================================================
SELECT 
  COUNT(DISTINCT o.order_id) as total_orders,
  SUM(oi.price + oi.freight_value) as total_revenue,
  SUM(oi.price + oi.freight_value) / COUNT(DISTINCT o.order_id) as AOV
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
WHERE o.order_status != 'canceled';

-- =====================================================
-- TASK 2: Monthly Sales Trend (For Line Chart)
-- =====================================================
SELECT 
  DATE_FORMAT(order_purchase_timestamp, '%Y-%m') as month,
  COUNT(DISTINCT order_id) as orders,
  SUM(delivery_time) / COUNT(*) as avg_delivery_days
FROM orders
WHERE order_status = 'delivered'
GROUP BY month
ORDER BY month;

-- =====================================================
-- TASK 3: Top 10 Customers by Spending (VIP Customers)
-- =====================================================
SELECT 
  c.customer_id, c.customer_name, c.customer_city,
  COUNT(DISTINCT o.order_id) as total_orders,
  SUM(oi.price + oi.freight_value) as total_spent
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
JOIN order_items oi ON o.order_id = oi.order_id
GROUP BY c.customer_id, c.customer_name, c.customer_city
ORDER BY total_spent DESC
LIMIT 10;

-- =====================================================
-- TASK 4: Product Category Performance
-- =====================================================
SELECT 
  p.product_category_name,
  COUNT(DISTINCT oi.order_id) as orders,
  SUM(oi.price) as revenue,
  AVG(r.review_score) as avg_rating
FROM products p
JOIN order_items oi ON p.product_id = oi.product_id
LEFT JOIN reviews r ON oi.order_id = r.order_id
GROUP BY p.product_category_name
ORDER BY revenue DESC;

-- =====================================================
-- TASK 5: Payment Type Analysis
-- =====================================================
SELECT 
  payment_type,
  COUNT(*) as transaction_count,
  SUM(payment_value) as total_value,
  AVG(payment_value) as avg_ticket
FROM payments
GROUP BY payment_type
ORDER BY total_value DESC;

-- =====================================================
-- TASK 6: Delivery Performance - Late Delivery Analysis
-- =====================================================
SELECT 
  c.customer_state,
  COUNT(*) as total_delivered,
  SUM(CASE WHEN o.is_late = 1 THEN 1 ELSE 0 END) as late_deliveries,
  ROUND(SUM(CASE WHEN o.is_late = 1 THEN 1 ELSE 0 END)*100.0 / COUNT(*),2) as late_pct,
  AVG(o.delivery_time) as avg_delivery_time
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
WHERE o.order_status = 'delivered'
GROUP BY c.customer_state
ORDER BY late_pct DESC;

-- =====================================================
-- TASK 7: Top 10 Sellers by Revenue & Performance
-- =====================================================
SELECT 
  s.seller_id, s.seller_city, s.seller_state,
  COUNT(DISTINCT oi.order_id) as orders_fulfilled,
  SUM(oi.price + oi.freight_value) as total_revenue,
  AVG(oi.price) as avg_product_price
FROM sellers s
JOIN order_items oi ON s.seller_id = oi.seller_id
GROUP BY s.seller_id, s.seller_city, s.seller_state
ORDER BY total_revenue DESC
LIMIT 10;

-- =====================================================
-- TASK 8: Review Score vs Delivery Time Correlation
-- =====================================================
SELECT 
  r.review_score,
  COUNT(*) as review_count,
  AVG(o.delivery_time) as avg_delivery_days,
  AVG(o.is_late) as late_rate
FROM reviews r
JOIN orders o ON r.order_id = o.order_id
WHERE r.review_score IS NOT NULL
GROUP BY r.review_score
ORDER BY r.review_score;

-- =====================================================
-- TASK 9: RFM Analysis - Customer Segmentation (MOST ASKED IN INTERVIEW)
-- =====================================================
SELECT customer_id,
  DATEDIFF((SELECT MAX(order_purchase_timestamp) FROM orders), MAX(order_purchase_timestamp)) as recency,
  COUNT(DISTINCT order_id) as frequency,
  SUM(order_value) as monetary,
  CASE 
    WHEN COUNT(DISTINCT order_id) >= 5 THEN 'Champion'
    WHEN DATEDIFF((SELECT MAX(order_purchase_timestamp) FROM orders), MAX(order_purchase_timestamp)) <= 30 THEN 'Recent Buyer'
    WHEN COUNT(DISTINCT order_id) = 1 THEN 'One-Time Buyer'
    ELSE 'Regular'
  END as segment
FROM (
  SELECT o.customer_id, o.order_id, o.order_purchase_timestamp, SUM(oi.price) as order_value
  FROM orders o JOIN order_items oi ON o.order_id = oi.order_id
  GROUP BY o.customer_id, o.order_id, o.order_purchase_timestamp
) t
GROUP BY customer_id;

-- =====================================================
-- TASK 10: Window Function - Rank Top Products per Category
-- =====================================================
SELECT * FROM (
  SELECT 
    p.product_category_name,
    p.product_id,
    SUM(oi.price) as revenue,
    RANK() OVER (PARTITION BY p.product_category_name ORDER BY SUM(oi.price) DESC) as rank_in_category
  FROM products p
  JOIN order_items oi ON p.product_id = oi.product_id
  GROUP BY p.product_category_name, p.product_id
) ranked
WHERE rank_in_category <= 3;

-- =====================================================
-- TASK 11: Repeat Purchase Rate & Customer Retention
-- =====================================================
SELECT 
  COUNT(DISTINCT CASE WHEN order_count = 1 THEN customer_id END) as one_time_customers,
  COUNT(DISTINCT CASE WHEN order_count > 1 THEN customer_id END) as repeat_customers,
  ROUND(COUNT(DISTINCT CASE WHEN order_count > 1 THEN customer_id END)*100.0 / COUNT(DISTINCT customer_id),2) as repeat_rate
FROM (
  SELECT customer_id, COUNT(DISTINCT order_id) as order_count
  FROM orders
  GROUP BY customer_id
) t;

-- =====================================================
-- TASK 12: Order Status Funnel / Cancellation Rate by State
-- =====================================================
SELECT 
  c.customer_state,
  COUNT(*) as total_orders,
  SUM(CASE WHEN o.order_status = 'delivered' THEN 1 ELSE 0 END) as delivered,
  SUM(CASE WHEN o.order_status = 'canceled' THEN 1 ELSE 0 END) as canceled,
  ROUND(SUM(CASE WHEN o.order_status = 'canceled' THEN 1 ELSE 0 END)*100.0/COUNT(*),2) as cancel_rate
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
GROUP BY c.customer_state
ORDER BY cancel_rate DESC;

-- =====================================================
-- TASK 13: Average Freight Value & Price by Product Category
-- =====================================================
SELECT 
  p.product_category_name,
  AVG(oi.freight_value) as avg_freight,
  AVG(oi.price) as avg_price,
  AVG(oi.freight_value)/AVG(oi.price)*100 as freight_pct_of_price
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
GROUP BY p.product_category_name
ORDER BY avg_freight DESC
LIMIT 10;

-- =====================================================
-- TASK 14: Customer Lifetime Value (CLV) - Top 20
-- =====================================================
SELECT 
  c.customer_id, c.customer_name, c.customer_city,
  MIN(o.order_purchase_timestamp) as first_order,
  MAX(o.order_purchase_timestamp) as last_order,
  DATEDIFF(MAX(o.order_purchase_timestamp), MIN(o.order_purchase_timestamp)) as customer_lifespan_days,
  COUNT(DISTINCT o.order_id) as total_orders,
  SUM(oi.price + oi.freight_value) as CLV
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
JOIN order_items oi ON o.order_id = oi.order_id
GROUP BY c.customer_id, c.customer_name, c.customer_city
ORDER BY CLV DESC
LIMIT 20;

-- TASK 15: YoY Growth & Running Total (Advanced Window)
SELECT 
  DATE_FORMAT(order_purchase_timestamp, '%Y-%m') as month,
  COUNT(DISTINCT order_id) as orders_this_month,
  SUM(COUNT(DISTINCT order_id)) OVER (ORDER BY DATE_FORMAT(order_purchase_timestamp, '%Y-%m')) as running_total_orders,
  LAG(COUNT(DISTINCT order_id)) OVER (ORDER BY DATE_FORMAT(order_purchase_timestamp, '%Y-%m')) as prev_month_orders,
  ROUND((COUNT(DISTINCT order_id) - LAG(COUNT(DISTINCT order_id)) OVER (ORDER BY DATE_FORMAT(order_purchase_timestamp, '%Y-%m')))*100.0 / 
  LAG(COUNT(DISTINCT order_id)) OVER (ORDER BY DATE_FORMAT(order_purchase_timestamp, '%Y-%m')),2) as mom_growth_pct
FROM orders
GROUP BY month
ORDER BY month;

-- 16. Delivery performance & late-order rate by month
SELECT
  DATE_FORMAT(o.order_purchase_timestamp, '%Y-%m') AS order_month,
  COUNT(*) AS total_orders,
  ROUND(AVG(TIMESTAMPDIFF(HOUR, o.order_purchase_timestamp, o.order_delivered_customer_date) / 24.0), 2) AS avg_delivery_days,
  ROUND(AVG(CASE WHEN o.order_delivered_customer_date > o.order_estimated_delivery_date THEN 1 ELSE 0 END) * 100, 2) AS late_pct
FROM orders o
WHERE o.order_status = 'delivered'
GROUP BY order_month
ORDER BY order_month;

-- 17. Bad review rate vs. late delivery (CTE)
WITH order_reviews AS (
  SELECT
    o.order_id,
    CASE WHEN o.order_delivered_customer_date > o.order_estimated_delivery_date THEN 1 ELSE 0 END AS is_late,
    CASE WHEN r.review_score <= 2 THEN 1 ELSE 0 END AS is_bad_review
  FROM orders o
  JOIN reviews r ON o.order_id = r.order_id
  WHERE o.order_status = 'delivered'
)
SELECT
  is_late,
  COUNT(*) AS orders_cnt,
  ROUND(AVG(is_bad_review) * 100, 2) AS bad_review_pct
FROM order_reviews
GROUP BY is_late;

-- 18. RFM customer metrics for segmentation
SELECT
  c.customer_unique_id,
  DATEDIFF(CURDATE(), MAX(o.order_purchase_timestamp)) AS recency_days,
  COUNT(DISTINCT o.order_id) AS frequency_orders,
  ROUND(SUM(p.payment_value), 2) AS monetary_value
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
JOIN payments p ON o.order_id = p.order_id
WHERE o.order_status = 'delivered'
GROUP BY c.customer_unique_id;

-- 19. Top sellers by revenue & rank using window functions
SELECT
  oi.seller_id,
  ROUND(SUM(oi.price + oi.freight_value), 2) AS gross_revenue,
  DENSE_RANK() OVER (ORDER BY SUM(oi.price + oi.freight_value) DESC) AS revenue_rank
FROM order_items oi
GROUP BY oi.seller_id
LIMIT 20;