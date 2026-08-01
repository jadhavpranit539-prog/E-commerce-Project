"""
Loads raw_transactions.csv into SQLite, runs the cleaning & aggregation
queries from sql_queries.sql, prints KPI results, and exports the
cleaned table to cleaned_transactions.csv (used by Power BI / Python analysis).
"""
import sqlite3
import pandas as pd

conn = sqlite3.connect(":memory:")

raw = pd.read_csv("raw_transactions.csv")
customers = pd.read_csv("customers.csv")
raw.to_sql("raw_transactions", conn, index=False, if_exists="replace")
customers.to_sql("customers", conn, index=False, if_exists="replace")

print(f"Rows before cleaning: {len(raw):,}")

cur = conn.cursor()

# ---- 1. Cleaning steps ----
cur.execute("""
    DELETE FROM raw_transactions
    WHERE rowid NOT IN (
        SELECT MIN(rowid) FROM raw_transactions
        GROUP BY order_id, customer_id, order_date, product_name, quantity, unit_price
    )
""")
cur.execute("DELETE FROM raw_transactions WHERE customer_id IS NULL OR TRIM(customer_id) = ''")

cur.execute("""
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
    )
""")
cur.execute("DELETE FROM raw_transactions WHERE quantity <= 0")

cur.execute("""
    WITH mean_calc AS (SELECT AVG(unit_price) AS mean_price FROM raw_transactions),
    var_calc AS (
        SELECT AVG((unit_price - mean_price) * (unit_price - mean_price)) AS variance
        FROM raw_transactions, mean_calc
    )
    DELETE FROM raw_transactions
    WHERE unit_price > (SELECT mean_price FROM mean_calc) + 4 * (SELECT SQRT(variance) FROM var_calc)
""")

cur.execute("""
    UPDATE raw_transactions
    SET revenue = ROUND(quantity * unit_price * (1 - discount_pct / 100.0), 2)
""")
conn.commit()

cleaned_count = cur.execute("SELECT COUNT(*) FROM raw_transactions").fetchone()[0]
print(f"Rows after cleaning:  {cleaned_count:,}")

# ---- 2. KPI queries ----
def show(title, query):
    print(f"\n=== {title} ===")
    result = pd.read_sql(query, conn)
    print(result.to_string(index=False))
    return result

kpi = show("Overall KPIs", """
    SELECT
        COUNT(DISTINCT order_id) AS total_orders,
        ROUND(SUM(revenue), 2) AS total_revenue,
        ROUND(SUM(revenue) * 1.0 / COUNT(DISTINCT order_id), 2) AS avg_order_value
    FROM raw_transactions WHERE order_status != 'Cancelled'
""")

cat_rev = show("Revenue by Category (% of total)", """
    SELECT category, ROUND(SUM(revenue),2) AS category_revenue,
           ROUND(100.0*SUM(revenue)/(SELECT SUM(revenue) FROM raw_transactions WHERE order_status!='Cancelled'),2) AS pct_of_total
    FROM raw_transactions WHERE order_status != 'Cancelled'
    GROUP BY category ORDER BY category_revenue DESC
""")

monthly = show("Monthly Revenue Trend", """
    SELECT strftime('%Y-%m', order_date) AS month, ROUND(SUM(revenue),2) AS monthly_revenue,
           COUNT(DISTINCT order_id) AS orders
    FROM raw_transactions WHERE order_status != 'Cancelled'
    GROUP BY month ORDER BY month
""")

region = show("Revenue by Region", """
    SELECT region, COUNT(DISTINCT order_id) AS orders, ROUND(SUM(revenue),2) AS revenue
    FROM raw_transactions WHERE order_status != 'Cancelled'
    GROUP BY region ORDER BY revenue DESC
""")

retention = show("Customer Retention Rate", """
    WITH customer_months AS (
        SELECT customer_id, COUNT(DISTINCT strftime('%Y-%m', order_date)) AS active_months
        FROM raw_transactions WHERE order_status != 'Cancelled'
        GROUP BY customer_id
    )
    SELECT ROUND(100.0*SUM(CASE WHEN active_months>1 THEN 1 ELSE 0 END)/COUNT(*),2) AS retention_rate_pct,
           COUNT(*) AS total_customers,
           SUM(CASE WHEN active_months>1 THEN 1 ELSE 0 END) AS retained_customers
    FROM customer_months
""")

top_products = show("Top 10 Products by Revenue", """
    SELECT product_name, category, ROUND(SUM(revenue),2) AS revenue, SUM(quantity) AS units_sold
    FROM raw_transactions WHERE order_status != 'Cancelled'
    GROUP BY product_name, category ORDER BY revenue DESC LIMIT 10
""")

# ---- 3. Export cleaned data for Power BI / Python ----
cleaned = pd.read_sql("SELECT * FROM raw_transactions", conn)
cleaned.to_csv("cleaned_transactions.csv", index=False)
print(f"\ncleaned_transactions.csv exported -> {len(cleaned):,} rows")

conn.close()
