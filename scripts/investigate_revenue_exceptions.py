
import pandas as pd
from pathlib import Path

print("\nREVENUE EXCEPTION INVESTIGATION")
print("=" * 65)

INPUT_PATH = Path("data/processed/classified_transactions.csv")
REPORT_PATH = Path("reports/revenue_exception_investigation.txt")
DETAIL_PATH = Path("data/processed/revenue_exception_details.csv")

df = pd.read_csv(INPUT_PATH)

# Ensure numeric columns
for col in ["Quantity", "UnitPrice", "Line_Amount"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

# --------------------------------------------------
# 1. INVESTIGATE NON-MERCHANDISE TRANSACTIONS
# --------------------------------------------------

exceptions = df[df["Item_Category"] != "product"].copy()

category_summary = (
    exceptions.groupby("Item_Category")
    .agg(
        Rows=("InvoiceNo", "size"),
        Unique_Invoices=("InvoiceNo", "nunique"),
        Positive_Values=("Line_Amount", lambda x: (x > 0).sum()),
        Negative_Values=("Line_Amount", lambda x: (x < 0).sum()),
        Zero_Values=("Line_Amount", lambda x: (x == 0).sum()),
        Total_Quantity=("Quantity", "sum"),
        Total_Value=("Line_Amount", "sum")
    )
    .sort_values("Rows", ascending=False)
)

# --------------------------------------------------
# 2. INVESTIGATE EACH EXCEPTION CODE
# --------------------------------------------------

code_summary = (
    exceptions.groupby(
        ["Item_Category", "StockCode", "Description"],
        dropna=False
    )
    .agg(
        Rows=("InvoiceNo", "size"),
        Unique_Invoices=("InvoiceNo", "nunique"),
        Total_Quantity=("Quantity", "sum"),
        Total_Value=("Line_Amount", "sum"),
        Minimum_Value=("Line_Amount", "min"),
        Maximum_Value=("Line_Amount", "max")
    )
    .reset_index()
    .sort_values(["Item_Category", "Rows"], ascending=[True, False])
)

# --------------------------------------------------
# 3. INVESTIGATE CANCELLATIONS AND RETURNS
# --------------------------------------------------

cancellations = df[
    df["Transaction_Status"] == "cancellation"
].copy()

returns = df[
    df["Transaction_Status"] == "return_or_negative_quantity"
].copy()

cancellation_summary = (
    cancellations.groupby(["Item_Category", "StockCode", "Description"],
                           dropna=False)
    .agg(
        Rows=("InvoiceNo", "size"),
        Unique_Invoices=("InvoiceNo", "nunique"),
        Total_Quantity=("Quantity", "sum"),
        Total_Value=("Line_Amount", "sum")
    )
    .reset_index()
    .sort_values("Rows", ascending=False)
)

return_summary = (
    returns.groupby(["Item_Category", "StockCode", "Description"],
                    dropna=False)
    .agg(
        Rows=("InvoiceNo", "size"),
        Unique_Invoices=("InvoiceNo", "nunique"),
        Total_Quantity=("Quantity", "sum"),
        Total_Value=("Line_Amount", "sum")
    )
    .reset_index()
    .sort_values("Rows", ascending=False)
)

# --------------------------------------------------
# 4. INVESTIGATE EXTREME EXCEPTION VALUES
# --------------------------------------------------

top_exception_values = (
    exceptions.assign(
        Absolute_Value=exceptions["Line_Amount"].abs()
    )
    .sort_values("Absolute_Value", ascending=False)
    .head(30)
)

# --------------------------------------------------
# 5. CHECK MERCHANDISE SALES AND RETURN TOTALS
# --------------------------------------------------

sales = df[df["Merchandise_Sales_Candidate"] == True]
merchandise_returns = df[
    df["Merchandise_Return_Candidate"] == True
]

sales_value = sales["Line_Amount"].sum()
return_value = merchandise_returns["Line_Amount"].sum()

# --------------------------------------------------
# 6. SAVE EXCEPTION DETAIL DATASET
# --------------------------------------------------

DETAIL_PATH.parent.mkdir(parents=True, exist_ok=True)
REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

exceptions.to_csv(DETAIL_PATH, index=False)

# --------------------------------------------------
# 7. GENERATE INVESTIGATION REPORT
# --------------------------------------------------

with open(REPORT_PATH, "w", encoding="utf-8") as f:

    f.write("REVENUE EXCEPTION INVESTIGATION REPORT\n")
    f.write("=" * 70 + "\n\n")

    f.write(f"Total classified rows: {len(df):,}\n")
    f.write(f"Non-merchandise exception rows: {len(exceptions):,}\n")
    f.write(f"Merchandise sales candidate rows: {len(sales):,}\n")
    f.write(f"Merchandise return candidate rows: {len(merchandise_returns):,}\n\n")

    f.write("1. EXCEPTION CATEGORY SUMMARY\n")
    f.write("-" * 70 + "\n")
    f.write(category_summary.to_string())
    f.write("\n\n")

    f.write("2. EXCEPTION STOCK CODE SUMMARY\n")
    f.write("-" * 70 + "\n")
    f.write(code_summary.to_string(index=False))
    f.write("\n\n")

    f.write("3. CANCELLATION SUMMARY\n")
    f.write("-" * 70 + "\n")
    f.write(cancellation_summary.to_string(index=False))
    f.write("\n\n")

    f.write("4. NEGATIVE QUANTITY / RETURN SUMMARY\n")
    f.write("-" * 70 + "\n")
    f.write(return_summary.to_string(index=False))
    f.write("\n\n")

    f.write("5. TOP 30 EXCEPTION TRANSACTIONS BY ABSOLUTE VALUE\n")
    f.write("-" * 70 + "\n")

    display_cols = [
        "InvoiceNo", "StockCode", "Description",
        "Item_Category", "Transaction_Status",
        "Quantity", "UnitPrice", "Line_Amount"
    ]

    f.write(
        top_exception_values[display_cols].to_string(index=False)
    )
    f.write("\n\n")

    f.write("6. MERCHANDISE CANDIDATE TOTALS\n")
    f.write("-" * 70 + "\n")
    f.write(f"Merchandise sales candidate value: {sales_value:,.2f}\n")
    f.write(f"Merchandise return candidate value: {return_value:,.2f}\n\n")

    f.write("NOTE:\n")
    f.write(
        "This report is investigative. It does not establish final "
        "accounting revenue or profit. Transactions must be reviewed "
        "before final metric definitions are adopted.\n"
    )

print("\nEXCEPTION CATEGORY SUMMARY")
print(category_summary)

print("\nMERCHANDISE CANDIDATE TOTALS")
print(f"Sales candidate value: {sales_value:,.2f}")
print(f"Return candidate value: {return_value:,.2f}")

print("\nInvestigation completed.")
print(f"Report: {REPORT_PATH.resolve()}")
print(f"Exception details: {DETAIL_PATH.resolve()}")
