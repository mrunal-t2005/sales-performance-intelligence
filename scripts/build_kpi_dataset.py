
import pandas as pd
from pathlib import Path

print("\nBUILDING ANALYTICS-READY KPI DATASETS")
print("=" * 65)

# --------------------------------------------------
# 1. PATHS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_PATH = BASE_DIR / "data/processed/classified_transactions.csv"
RECON_PATH = BASE_DIR / "data/processed/cancellation_reconciliation.csv"

OUTPUT_DIR = BASE_DIR / "data/processed"
REPORT_DIR = BASE_DIR / "reports"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------
# 2. LOAD AND PREPARE DATA
# --------------------------------------------------

df = pd.read_csv(INPUT_PATH)
recon = pd.read_csv(RECON_PATH)

required_columns = [
    "InvoiceNo", "StockCode", "Description", "Quantity",
    "InvoiceDate", "UnitPrice", "CustomerID", "Country",
    "Line_Amount", "Item_Category", "Transaction_Status"
]

missing_columns = [
    col for col in required_columns if col not in df.columns
]

if missing_columns:
    raise ValueError(f"Missing required columns: {missing_columns}")

df["InvoiceDate"] = pd.to_datetime(
    df["InvoiceDate"], errors="coerce"
)

df["Quantity"] = pd.to_numeric(
    df["Quantity"], errors="coerce"
)

df["UnitPrice"] = pd.to_numeric(
    df["UnitPrice"], errors="coerce"
)

df["Line_Amount"] = pd.to_numeric(
    df["Line_Amount"], errors="coerce"
)

df["CustomerID"] = pd.to_numeric(
    df["CustomerID"], errors="coerce"
)

# --------------------------------------------------
# 3. CREATE SALES FACT TABLE
# --------------------------------------------------

sales = df[
    (df["Item_Category"] == "product")
    & (df["Transaction_Status"] == "positive_transaction")
    & (df["Quantity"] > 0)
    & (df["Line_Amount"] > 0)
].copy()

sales = sales.dropna(
    subset=["InvoiceNo", "StockCode", "InvoiceDate", "Country"]
)

sales["Year"] = sales["InvoiceDate"].dt.year
sales["Month"] = sales["InvoiceDate"].dt.month
sales["Year_Month"] = sales["InvoiceDate"].dt.to_period("M").astype(str)
sales["Quarter"] = (
    sales["InvoiceDate"].dt.to_period("Q").astype(str)
)

sales["CustomerID"] = sales["CustomerID"].astype("Int64")

sales_fact_columns = [
    "InvoiceNo",
    "InvoiceDate",
    "Year",
    "Month",
    "Year_Month",
    "Quarter",
    "CustomerID",
    "Country",
    "StockCode",
    "Description",
    "Quantity",
    "UnitPrice",
    "Line_Amount"
]

sales_fact = sales[sales_fact_columns].copy()

sales_fact.to_csv(
    OUTPUT_DIR / "analytics_sales_fact.csv",
    index=False
)

# --------------------------------------------------
# 4. MONTHLY SALES KPIs
# --------------------------------------------------

monthly = (
    sales.groupby("Year_Month")
    .agg(
        Revenue_GBP=("Line_Amount", "sum"),
        Units_Sold=("Quantity", "sum"),
        Invoice_Count=("InvoiceNo", "nunique"),
        Customer_Count=("CustomerID", "nunique"),
        Transaction_Lines=("InvoiceNo", "size")
    )
    .reset_index()
)

monthly["Average_Order_Value_GBP"] = (
    monthly["Revenue_GBP"] / monthly["Invoice_Count"]
)

monthly["Revenue_Per_Customer_GBP"] = (
    monthly["Revenue_GBP"] / monthly["Customer_Count"]
)

monthly["Revenue_GBP"] = monthly["Revenue_GBP"].round(2)
monthly["Average_Order_Value_GBP"] = (
    monthly["Average_Order_Value_GBP"].round(2)
)
monthly["Revenue_Per_Customer_GBP"] = (
    monthly["Revenue_Per_Customer_GBP"].round(2)
)

monthly.to_csv(
    OUTPUT_DIR / "monthly_sales_kpis.csv",
    index=False
)

# --------------------------------------------------
# 5. COUNTRY / REGIONAL KPIs
# --------------------------------------------------

country = (
    sales.groupby("Country")
    .agg(
        Revenue_GBP=("Line_Amount", "sum"),
        Units_Sold=("Quantity", "sum"),
        Invoice_Count=("InvoiceNo", "nunique"),
        Customer_Count=("CustomerID", "nunique"),
        Transaction_Lines=("InvoiceNo", "size")
    )
    .reset_index()
)

country["Average_Order_Value_GBP"] = (
    country["Revenue_GBP"] / country["Invoice_Count"]
)

country["Revenue_GBP"] = country["Revenue_GBP"].round(2)
country["Average_Order_Value_GBP"] = (
    country["Average_Order_Value_GBP"].round(2)
)

country = country.sort_values(
    "Revenue_GBP", ascending=False
)

country.to_csv(
    OUTPUT_DIR / "country_sales_kpis.csv",
    index=False
)

# --------------------------------------------------
# 6. PRODUCT PERFORMANCE KPIs
# --------------------------------------------------

def representative_description(series):
    descriptions = series.dropna().astype(str)
    if descriptions.empty:
        return "Unknown"
    modes = descriptions.mode()
    return modes.iloc[0] if not modes.empty else descriptions.iloc[0]


product = (
    sales.groupby("StockCode")
    .agg(
        Product_Description=("Description", representative_description),
        Revenue_GBP=("Line_Amount", "sum"),
        Units_Sold=("Quantity", "sum"),
        Invoice_Count=("InvoiceNo", "nunique"),
        Customer_Count=("CustomerID", "nunique"),
        Transaction_Lines=("InvoiceNo", "size")
    )
    .reset_index()
)

product["Average_Selling_Price_GBP"] = (
    product["Revenue_GBP"] / product["Units_Sold"]
)

product["Revenue_GBP"] = product["Revenue_GBP"].round(2)
product["Average_Selling_Price_GBP"] = (
    product["Average_Selling_Price_GBP"].round(2)
)

product = product.sort_values(
    "Revenue_GBP", ascending=False
)

product.to_csv(
    OUTPUT_DIR / "product_sales_kpis.csv",
    index=False
)

# --------------------------------------------------
# 7. CUSTOMER PERFORMANCE / RFM-READY KPIs
# --------------------------------------------------

customer_sales = sales.dropna(
    subset=["CustomerID"]
).copy()

reference_date = sales["InvoiceDate"].max()

customer = (
    customer_sales.groupby("CustomerID")
    .agg(
        First_Purchase_Date=("InvoiceDate", "min"),
        Last_Purchase_Date=("InvoiceDate", "max"),
        Revenue_GBP=("Line_Amount", "sum"),
        Units_Purchased=("Quantity", "sum"),
        Invoice_Count=("InvoiceNo", "nunique"),
        Transaction_Lines=("InvoiceNo", "size")
    )
    .reset_index()
)

customer["Recency_Days"] = (
    reference_date - customer["Last_Purchase_Date"]
).dt.days

customer["Average_Order_Value_GBP"] = (
    customer["Revenue_GBP"] / customer["Invoice_Count"]
)

customer["Revenue_GBP"] = customer["Revenue_GBP"].round(2)
customer["Average_Order_Value_GBP"] = (
    customer["Average_Order_Value_GBP"].round(2)
)

customer["CustomerID"] = customer["CustomerID"].astype("Int64")

customer = customer.sort_values(
    "Revenue_GBP", ascending=False
)

customer.to_csv(
    OUTPUT_DIR / "customer_sales_kpis.csv",
    index=False
)

# --------------------------------------------------
# 8. CANCELLATION SUMMARY
# --------------------------------------------------

required_recon_columns = [
    "Reconciliation_Status",
    "Matched_Value",
    "Unmatched_Value",
    "Matched_Quantity",
    "Unmatched_Quantity"
]

missing_recon_columns = [
    col for col in required_recon_columns
    if col not in recon.columns
]

if missing_recon_columns:
    raise ValueError(
        f"Missing reconciliation columns: {missing_recon_columns}"
    )

cancellation_summary = (
    recon.groupby("Reconciliation_Status")
    .agg(
        Cancellation_Lines=("Reconciliation_Status", "size"),
        Matched_Value_GBP=("Matched_Value", "sum"),
        Unmatched_Value_GBP=("Unmatched_Value", "sum"),
        Matched_Quantity=("Matched_Quantity", "sum"),
        Unmatched_Quantity=("Unmatched_Quantity", "sum")
    )
    .reset_index()
)

cancellation_summary.to_csv(
    OUTPUT_DIR / "cancellation_kpis.csv",
    index=False
)

# --------------------------------------------------
# 9. NON-MERCHANDISE TRANSACTION SUMMARY
# --------------------------------------------------

non_merchandise = df[
    df["Item_Category"] != "product"
].copy()

category_summary = (
    non_merchandise.groupby(
        ["Item_Category", "Transaction_Status"],
        dropna=False
    )
    .agg(
        Transaction_Lines=("InvoiceNo", "size"),
        Invoice_Count=("InvoiceNo", "nunique"),
        Quantity=("Quantity", "sum"),
        Transaction_Value_GBP=("Line_Amount", "sum")
    )
    .reset_index()
)

category_summary["Transaction_Value_GBP"] = (
    category_summary["Transaction_Value_GBP"].round(2)
)

category_summary.to_csv(
    OUTPUT_DIR / "non_merchandise_summary.csv",
    index=False
)

# --------------------------------------------------
# 10. VALIDATION
# --------------------------------------------------

source_sales_value = sales["Line_Amount"].sum()
fact_sales_value = sales_fact["Line_Amount"].sum()

monthly_sales_value = monthly["Revenue_GBP"].sum()
country_sales_value = country["Revenue_GBP"].sum()
product_sales_value = product["Revenue_GBP"].sum()

tolerance = 0.02

checks = {
    "Sales fact revenue matches source": abs(
        source_sales_value - fact_sales_value
    ) < tolerance,

    "Monthly revenue reconciles": abs(
        source_sales_value - monthly_sales_value
    ) < tolerance,

    "Country revenue reconciles": abs(
        source_sales_value - country_sales_value
    ) < tolerance,

    "Product revenue reconciles": abs(
        source_sales_value - product_sales_value
    ) < tolerance,

    "Sales fact contains only positive product transactions": (
        (sales_fact["Quantity"] > 0).all()
        and (sales_fact["Line_Amount"] > 0).all()
    )
}

print("\nVALIDATION CHECKS")
print("-" * 65)

for check, passed in checks.items():
    print(f"{check}: {'PASSED' if passed else 'FAILED'}")

if not all(checks.values()):
    raise ValueError("One or more KPI validation checks failed.")

# --------------------------------------------------
# 11. DATASET SUMMARY
# --------------------------------------------------

report = f"""ANALYTICS-READY KPI DATASET REPORT
============================================================

SOURCE
------------------------------------------------------------
Input rows: {len(df):,}
Source columns: {len(df.columns)}
Date range: {sales['InvoiceDate'].min()} to {sales['InvoiceDate'].max()}

SALES FACT
------------------------------------------------------------
Sales transaction rows: {len(sales_fact):,}
Gross merchandise sales candidate: GBP {source_sales_value:,.2f}
Unique invoices: {sales['InvoiceNo'].nunique():,}
Unique known customers: {sales['CustomerID'].nunique():,}
Unique products: {sales['StockCode'].nunique():,}
Countries: {sales['Country'].nunique():,}

AGGREGATE DATASETS
------------------------------------------------------------
Monthly KPI rows: {len(monthly):,}
Country KPI rows: {len(country):,}
Product KPI rows: {len(product):,}
Customer KPI rows: {len(customer):,}
Cancellation KPI rows: {len(cancellation_summary):,}
Non-merchandise summary rows: {len(category_summary):,}

REVENUE RECONCILIATION
------------------------------------------------------------
Sales fact revenue: GBP {fact_sales_value:,.2f}
Monthly revenue: GBP {monthly_sales_value:,.2f}
Country revenue: GBP {country_sales_value:,.2f}
Product revenue: GBP {product_sales_value:,.2f}

VALIDATION
------------------------------------------------------------
"""

for check, passed in checks.items():
    report += f"{check}: {'PASSED' if passed else 'FAILED'}\n"

report += """
IMPORTANT
------------------------------------------------------------
Gross merchandise sales is an analytical sales candidate.
Cancellation exposure is maintained separately.
The dataset does not represent audited accounting net revenue.

Customer recency is calculated relative to the latest transaction
date in the available dataset, not the current calendar date.
"""

report_path = REPORT_DIR / "kpi_dataset_report.txt"
report_path.write_text(report, encoding="utf-8")

# --------------------------------------------------
# 12. DISPLAY OUTPUTS
# --------------------------------------------------

print("\nDATASET SUMMARY")
print("-" * 65)
print("Sales fact rows:", len(sales_fact))
print("Monthly KPI rows:", len(monthly))
print("Country KPI rows:", len(country))
print("Product KPI rows:", len(product))
print("Customer KPI rows:", len(customer))
print("Gross merchandise sales: GBP", round(source_sales_value, 2))

print("\nTOP 5 COUNTRIES")
print(country[["Country", "Revenue_GBP"]].head(5).to_string(index=False))

print("\nTOP 5 PRODUCTS")
print(
    product[["StockCode", "Product_Description", "Revenue_GBP"]]
    .head(5).to_string(index=False)
)

print("\nTOP 5 CUSTOMERS")
print(
    customer[["CustomerID", "Revenue_GBP", "Invoice_Count"]]
    .head(5).to_string(index=False)
)

print("\nOUTPUT FILES")
print("analytics_sales_fact.csv")
print("monthly_sales_kpis.csv")
print("country_sales_kpis.csv")
print("product_sales_kpis.csv")
print("customer_sales_kpis.csv")
print("cancellation_kpis.csv")
print("non_merchandise_summary.csv")
print("reports/kpi_dataset_report.txt")

print("\nKPI DATASET GENERATION COMPLETED.")
