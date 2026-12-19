
import pandas as pd
from pathlib import Path

print("\nNON-STANDARD STOCK CODE AUDIT")
print("=" * 65)

INPUT_PATH = Path("data/processed/cleaned_transactions.csv")
REPORT_PATH = Path("reports/nonstandard_code_audit.txt")

df = pd.read_csv(INPUT_PATH)

df["StockCode"] = df["StockCode"].astype(str).str.strip()
df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")
df["UnitPrice"] = pd.to_numeric(df["UnitPrice"], errors="coerce")
df["Line_Amount"] = df["Quantity"] * df["UnitPrice"]

# --------------------------------------------------
# 1. IDENTIFY STANDARD PRODUCT-CODE PATTERNS
# --------------------------------------------------

# Examples: 85123A, 85099B, 23166, 84534B
# These are treated as valid product-code patterns.
standard_pattern = df["StockCode"].str.fullmatch(
    r"\d+[A-Za-z]*"
)

standard_products = df[standard_pattern].copy()
nonstandard_candidates = df[~standard_pattern].copy()

# --------------------------------------------------
# 2. AUDIT NON-STANDARD CODE CANDIDATES
# --------------------------------------------------

candidate_summary = (
    nonstandard_candidates
    .groupby(["StockCode", "Description"], dropna=False)
    .agg(
        Rows=("InvoiceNo", "size"),
        Unique_Invoices=("InvoiceNo", "nunique"),
        Total_Quantity=("Quantity", "sum"),
        Total_Value=("Line_Amount", "sum"),
        Positive_Rows=("Quantity", lambda x: (x > 0).sum()),
        Negative_Rows=("Quantity", lambda x: (x < 0).sum())
    )
    .reset_index()
    .sort_values("Rows", ascending=False)
)

# --------------------------------------------------
# 3. HIGH-VALUE PRODUCT TRANSACTION INVESTIGATION
# --------------------------------------------------

product_sales = standard_products[
    (standard_products["Quantity"] > 0) &
    (standard_products["UnitPrice"] > 0)
].copy()

product_sales["Line_Amount"] = (
    product_sales["Quantity"] * product_sales["UnitPrice"]
)

q99 = product_sales["Line_Amount"].quantile(0.99)
p99 = product_sales["UnitPrice"].quantile(0.99)

high_value_transactions = product_sales[
    product_sales["Line_Amount"] >= q99
].sort_values("Line_Amount", ascending=False)

high_price_transactions = product_sales[
    product_sales["UnitPrice"] >= p99
].sort_values("UnitPrice", ascending=False)

# --------------------------------------------------
# 4. GENERATE REPORT
# --------------------------------------------------

REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

with open(REPORT_PATH, "w", encoding="utf-8") as f:

    f.write("NON-STANDARD STOCK CODE AUDIT\n")
    f.write("=" * 65 + "\n\n")

    f.write(f"Total cleaned rows: {len(df):,}\n")
    f.write(f"Standard-pattern product rows: {len(standard_products):,}\n")
    f.write(f"Non-standard code candidate rows: {len(nonstandard_candidates):,}\n\n")

    f.write("IMPORTANT:\n")
    f.write(
        "Non-standard candidates are not automatically special transactions. "
        "They require manual review.\n\n"
    )

    f.write("NON-STANDARD CODE CANDIDATES\n")
    f.write("-" * 65 + "\n")
    f.write(candidate_summary.to_string(index=False))
    f.write("\n\n")

    f.write("HIGH-VALUE PRODUCT TRANSACTIONS (TOP 30)\n")
    f.write("-" * 65 + "\n")
    f.write(
        high_value_transactions[
            ["InvoiceNo", "StockCode", "Description",
             "Quantity", "UnitPrice", "Line_Amount"]
        ].head(30).to_string(index=False)
    )
    f.write("\n\n")

    f.write("HIGH UNIT-PRICE PRODUCT TRANSACTIONS (TOP 30)\n")
    f.write("-" * 65 + "\n")
    f.write(
        high_price_transactions[
            ["InvoiceNo", "StockCode", "Description",
             "Quantity", "UnitPrice", "Line_Amount"]
        ].head(30).to_string(index=False)
    )
    f.write("\n\n")

    f.write(f"99th percentile line value: {q99:.2f}\n")
    f.write(f"99th percentile unit price: {p99:.2f}\n")

print("Audit completed successfully.")
print(f"Standard-pattern product rows: {len(standard_products):,}")
print(f"Non-standard candidate rows: {len(nonstandard_candidates):,}")
print(f"99th percentile line value: {q99:.2f}")
print(f"99th percentile unit price: {p99:.2f}")
print(f"\nReport saved to: {REPORT_PATH.resolve()}")
