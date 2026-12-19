
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT = BASE_DIR / "data/processed/analytics_sales_fact.csv"
OUTPUT = BASE_DIR / "data/processed/unknown_customer_revenue.csv"

df = pd.read_csv(INPUT)

df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
df["Line_Amount"] = pd.to_numeric(df["Line_Amount"])
df["Year_Month"] = df["InvoiceDate"].dt.to_period("M").astype(str)

df["Customer_Type"] = df["CustomerID"].apply(
    lambda x: "Unknown Customer" if pd.isna(x) else "Identified Customer"
)

monthly = (
    df.groupby(["Year_Month", "Customer_Type"])
    .agg(
        Revenue_GBP=("Line_Amount", "sum"),
        Transaction_Lines=("InvoiceNo", "size"),
        Invoice_Count=("InvoiceNo", "nunique")
    )
    .reset_index()
)

monthly["Revenue_GBP"] = monthly["Revenue_GBP"].round(2)

monthly.to_csv(OUTPUT, index=False)

print("\nUNKNOWN CUSTOMER REVENUE ANALYSIS")
print("=" * 65)

print("\nMONTHLY BREAKDOWN")
print(monthly.to_string(index=False))

unknown = df[df["CustomerID"].isna()]
identified = df[df["CustomerID"].notna()]

total_revenue = df["Line_Amount"].sum()
unknown_revenue = unknown["Line_Amount"].sum()

print("\nOVERALL SUMMARY")
print("-" * 65)
print("Total revenue: GBP", round(total_revenue, 2))
print("Identified customer revenue: GBP",
      round(identified["Line_Amount"].sum(), 2))
print("Unknown customer revenue: GBP",
      round(unknown_revenue, 2))
print("Unknown customer revenue share (%):",
      round(unknown_revenue / total_revenue * 100, 2))

print("\nSaved:", OUTPUT)
