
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

print("\nKPI OUTPUT QUALITY AUDIT")
print("=" * 75)

failed = False

for filename in files:
    path = DATA_DIR / filename

    print(f"\nFILE: {filename}")
    print("-" * 60)

    if not path.exists():
        print("STATUS: MISSING")
        failed = True
        continue

    data = pd.read_csv(path)

    duplicate_rows = data.duplicated().sum()
    missing_values = data.isna().sum().sum()

    print("Rows:", len(data))
    print("Columns:", len(data.columns))
    print("Empty:", data.empty)
    print("Duplicate full rows:", duplicate_rows)
    print("Missing values:", missing_values)

    if data.empty:
        print("STATUS: FAILED - EMPTY FILE")
        failed = True
    else:
        print("STATUS: PRESENT")

print("\n" + "=" * 75)

if failed:
    print("AUDIT STATUS: REVIEW REQUIRED")
else:
    print("AUDIT STATUS: ALL FILES PRESENT AND NON-EMPTY")
