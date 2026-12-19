
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "processed"

files = [
    "analytics_sales_fact.csv",
    "monthly_sales_kpis.csv",
    "country_sales_kpis.csv",
    "product_sales_kpis.csv",
    "customer_sales_kpis.csv",
    "cancellation_kpis.csv",
    "non_merchandise_summary.csv",
]

print("\nCOLUMN-LEVEL MISSING VALUE AUDIT")
print("=" * 75)

for filename in files:
    path = DATA_DIR / filename
    data = pd.read_csv(path)

    missing = data.isna().sum()
    missing = missing[missing > 0]

    print(f"\nFILE: {filename}")
    print("-" * 60)

    if missing.empty:
        print("No missing values.")
    else:
        for column, count in missing.items():
            percentage = count / len(data) * 100
            print(
                f"{column}: {count:,} "
                f"({percentage:.2f}%)"
            )

# Inspect missing customer records in the sales fact
sales = pd.read_csv(
    DATA_DIR / "analytics_sales_fact.csv"
)

missing_customer = sales[sales["CustomerID"].isna()]

print("\nMISSING CUSTOMER ID INVESTIGATION")
print("-" * 60)
print("Sales rows without CustomerID:", len(missing_customer))
print(
    "Revenue from these rows: GBP",
    round(missing_customer["Line_Amount"].sum(), 2)
)
print(
    "Unique invoices affected:",
    missing_customer["InvoiceNo"].nunique()
)
print(
    "Unique products affected:",
    missing_customer["StockCode"].nunique()
)

print("\nAUDIT COMPLETED")
