# Power BI Dashboard — Build Guide

Data source: `cleaned_transactions.csv` (also load `customers.csv` for region/segment lookups)

## 1. Import Data
1. Power BI Desktop → **Get Data → Text/CSV** → select `cleaned_transactions.csv`
2. Repeat for `customers.csv`
3. In Power Query Editor, confirm data types:
   - `order_date` → Date
   - `revenue`, `unit_price` → Decimal Number
   - `quantity` → Whole Number
4. **Close & Apply**

## 2. Create Relationship
- Model view → drag `customer_id` (raw_transactions/cleaned_transactions) to `customer_id` (customers)
- Cardinality: Many-to-One, single direction

## 3. Add a Date Table (for proper time-intelligence filtering)
New Table (DAX):
```
DateTable = CALENDAR(MIN(cleaned_transactions[order_date]), MAX(cleaned_transactions[order_date]))
```
Then add columns: `Year = YEAR(DateTable[Date])`, `Month = FORMAT(DateTable[Date], "MMM YYYY")`.
Mark it as a **Date Table** (Table tools → Mark as Date Table). Relate `DateTable[Date]` → `cleaned_transactions[order_date]`.

## 4. Core DAX Measures

```DAX
Total Revenue = SUM(cleaned_transactions[revenue])

Total Orders = DISTINCTCOUNT(cleaned_transactions[order_id])

Average Order Value =
DIVIDE([Total Revenue], [Total Orders], 0)

Retained Customers =
CALCULATE(
    DISTINCTCOUNT(cleaned_transactions[customer_id]),
    FILTER(
        VALUES(cleaned_transactions[customer_id]),
        CALCULATE(DISTINCTCOUNT(cleaned_transactions[order_date])) > 1
    )
)

Total Customers = DISTINCTCOUNT(cleaned_transactions[customer_id])

Retention Rate % = DIVIDE([Retained Customers], [Total Customers], 0)

Electronics Revenue Share % =
DIVIDE(
    CALCULATE([Total Revenue], cleaned_transactions[category] = "Electronics"),
    [Total Revenue]
)

MoM Revenue Growth % =
VAR CurrMonth = [Total Revenue]
VAR PrevMonth = CALCULATE([Total Revenue], DATEADD(DateTable[Date], -1, MONTH))
RETURN DIVIDE(CurrMonth - PrevMonth, PrevMonth)
```

## 5. Dashboard Layout (1 page, 4 zones)

**Top KPI cards row** — 4 Card visuals:
`Total Revenue` | `Average Order Value` | `Retention Rate %` | `Total Orders`

**Left — Category concentration**: Clustered/Stacked Bar chart
- Axis: `category`, Value: `Total Revenue`
- Sort descending → visually shows Electronics/Home & Kitchen concentration

**Center — Monthly trend**: Line chart
- Axis: `DateTable[Month]`, Value: `Total Revenue`
- Shows Nov–Dec seasonal spikes

**Right — Region map or bar**: Filled Map or Bar chart
- Location: `region` (or Bar: Axis `region`, Value `Total Revenue`)

**Bottom — Top Products table**: Table visual with `product_name`, `category`, `Total Revenue`, `SUM(quantity)`, sorted descending, Top N filter = 10

## 6. Slicers / Filters (as per resume: "filterable by region and time")
- Add a **Slicer** visual bound to `region` (dropdown style)
- Add a **Slicer** visual bound to `DateTable[Date]` (between/range style) or `DateTable[Year]`
- Sync slicers across all visuals (Format → Edit Interactions, or use Sync Slicers pane)

## 7. Polish
- Theme: View → Themes → pick a clean corporate theme (or import a custom JSON theme)
- Add a title text box: "E-Commerce Sales & Customer Analytics Dashboard"
- Conditional formatting on the category bar chart: highlight Electronics bar in a different color to visually flag concentration risk
- Publish to Power BI Service (optional) → File → Publish

## 8. Screenshot for your portfolio/resume
Once built, File → Export → Export to PDF, or just screenshot the canvas — this becomes the image you attach to your resume/portfolio/LinkedIn post.
