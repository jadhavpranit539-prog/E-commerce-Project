-- =====================================================================
-- E-COMMERCE SALES & CUSTOMER ANALYTICS — SQL SCRIPTS
-- Tables: raw_transactions, customers
-- =====================================================================

-- ---------------------------------------------------------------------
-- STEP 1: DATA CLEANING
-- ---------------------------------------------------------------------

-- 1a. Remove exact duplicate transactions (kept the first occurrence)
DELETE FROM raw_transactions
WHERE rowid NOT IN (
    SELECT MIN(rowid)
    FROM raw_transactions
    GROUP BY order_id, customer_id, order_date, product_name, quantity, unit_price
);

-- 1b. Drop rows with missing customer_id (can't attribute revenue to a customer)
DELETE FROM raw_transactions
WHERE customer_id IS NULL OR TRIM(customer_id) = '';

-- 1c. Standardize category text (trim whitespace, fix casing)
UPDATE raw_transactions
SET category = TRIM(
    CASE
        WHEN LOWER(TRIM(category)) = 'electronics' THEN 'Electronics'
        WHEN LOWER(TRIM(category)) = 'fashion' THEN 'Fashion'
        WHEN LOWER(TRIM(category)) = 'home & kitchen' THEN 'Home & Kitchen'
        WHEN LOWER(TRIM(category)) = 'beauty & personal care' THEN 'Beauty & Personal Care'
        WHEN LOWER(TRIM(category)) = 'sports & fitness' THEN 'Sports & Fitness'
        WHEN LOWER(TRIM(category)) = 'books' THEN 'Books'
        WHEN LOWER(TRIM(category)) = 'grocery' THEN 'Grocery'
        ELSE category
    END
);

-- 1d. Remove data-entry errors: negative/zero quantity
DELETE FROM raw_transactions WHERE quantity <= 0;

-- 1e. Remove absurd price outliers (> mean + 4*stddev), computed via CTE
WITH mean_calc AS (
    SELECT AVG(unit_price) AS mean_price FROM raw_transactions
),
var_calc AS (
    SELECT AVG((unit_price - mean_price) * (unit_price - mean_price)) AS variance
    FROM raw_transactions, mean_calc
)
DELETE FROM raw_transactions
WHERE unit_price > (
    SELECT mean_price FROM mean_calc
) + 4 * (
    SELECT SQRT(variance) FROM var_calc
);
-- Note: in MySQL/Postgres this is simply: WHERE unit_price > (SELECT AVG(unit_price) + 4*STDDEV(unit_price) FROM raw_transactions)

-- 1e. Recompute revenue after cleaning (safety net in case of stray bad rows)
UPDATE raw_transactions
SET revenue = ROUND(quantity * unit_price * (1 - discount_pct / 100.0), 2);


-- ---------------------------------------------------------------------
-- STEP 2: KPI QUERIES
-- ---------------------------------------------------------------------

-- 2a. Total Revenue, Orders, Average Order Value (AOV)
SELECT
    COUNT(DISTINCT order_id)           AS total_orders,
    ROUND(SUM(revenue), 2)             AS total_revenue,
    ROUND(SUM(revenue) * 1.0 / COUNT(DISTINCT order_id), 2) AS avg_order_value
FROM raw_transactions
WHERE order_status != 'Cancelled';

-- 2b. Revenue by Category + % share of total (identifies concentration risk)
SELECT
    category,
    ROUND(SUM(revenue), 2) AS category_revenue,
    ROUND(100.0 * SUM(revenue) / (SELECT SUM(revenue) FROM raw_transactions WHERE order_status != 'Cancelled'), 2) AS pct_of_total_revenue
FROM raw_transactions
WHERE order_status != 'Cancelled'
GROUP BY category
ORDER BY category_revenue DESC;

-- 2c. Monthly revenue trend (for seasonality / line chart)
SELECT
    strftime('%Y-%m', order_date) AS month,
    ROUND(SUM(revenue), 2) AS monthly_revenue,
    COUNT(DISTINCT order_id) AS orders
FROM raw_transactions
WHERE order_status != 'Cancelled'
GROUP BY month
ORDER BY month;

-- 2d. Revenue & order count by Region
SELECT
    region,
    COUNT(DISTINCT order_id) AS orders,
    ROUND(SUM(revenue), 2) AS revenue
FROM raw_transactions
WHERE order_status != 'Cancelled'
GROUP BY region
ORDER BY revenue DESC;

-- 2e. Customer Retention Rate
-- (customers with more than 1 distinct order month = "retained")
WITH customer_months AS (
    SELECT customer_id, COUNT(DISTINCT strftime('%Y-%m', order_date)) AS active_months
    FROM raw_transactions
    WHERE order_status != 'Cancelled'
    GROUP BY customer_id
)
SELECT
    ROUND(100.0 * SUM(CASE WHEN active_months > 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS retention_rate_pct,
    COUNT(*) AS total_customers,
    SUM(CASE WHEN active_months > 1 THEN 1 ELSE 0 END) AS retained_customers
FROM customer_months;

-- 2f. Top 10 products by revenue
SELECT product_name, category, ROUND(SUM(revenue), 2) AS revenue, SUM(quantity) AS units_sold
FROM raw_transactions
WHERE order_status != 'Cancelled'
GROUP BY product_name, category
ORDER BY revenue DESC
LIMIT 10;


-- ---------------------------------------------------------------------
-- STEP 3: COHORT ANALYSIS (monthly acquisition cohorts, retention %)
-- ---------------------------------------------------------------------
WITH first_purchase AS (
    SELECT customer_id, MIN(strftime('%Y-%m', order_date)) AS cohort_month
    FROM raw_transactions
    WHERE order_status != 'Cancelled'
    GROUP BY customer_id
),
orders_with_cohort AS (
    SELECT
        t.customer_id,
        f.cohort_month,
        strftime('%Y-%m', t.order_date) AS order_month,
        -- months since first purchase
        (CAST(strftime('%Y', t.order_date) AS INT) * 12 + CAST(strftime('%m', t.order_date) AS INT))
        - (CAST(substr(f.cohort_month,1,4) AS INT) * 12 + CAST(substr(f.cohort_month,6,2) AS INT)) AS month_index
    FROM raw_transactions t
    JOIN first_purchase f ON t.customer_id = f.customer_id
    WHERE t.order_status != 'Cancelled'
)
SELECT
    cohort_month,
    month_index,
    COUNT(DISTINCT customer_id) AS active_customers
FROM orders_with_cohort
GROUP BY cohort_month, month_index
ORDER BY cohort_month, month_index;

-- ---------------------------------------------------------------------
-- STEP 4: EXPORT CLEANED TABLE (for Power BI / Python consumption)
-- ---------------------------------------------------------------------
-- SELECT * FROM raw_transactions;   -- this cleaned table is exported as cleaned_transactions.csv
