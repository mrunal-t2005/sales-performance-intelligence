
import pandas as pd
from pathlib import Path

print("\nBUILDING REVENUE METHODOLOGY")
print("=" * 65)

# --------------------------------------------------
# 1. PATHS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

TRANSACTIONS_PATH = BASE_DIR / "data/processed/classified_transactions.csv"
RECON_PATH = BASE_DIR / "data/processed/cancellation_reconciliation.csv"

REPORT_PATH = BASE_DIR / "reports/revenue_methodology.md"
SCENARIOS_PATH = BASE_DIR / "data/processed/revenue_scenarios.csv"

# --------------------------------------------------
# 2. LOAD DATA
# --------------------------------------------------

df = pd.read_csv(TRANSACTIONS_PATH)
recon = pd.read_csv(RECON_PATH)

df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")
df["Line_Amount"] = pd.to_numeric(df["Line_Amount"], errors="coerce")
df["CustomerID"] = pd.to_numeric(df["CustomerID"], errors="coerce")

# --------------------------------------------------
# 3. CALCULATE GROSS MERCHANDISE SALES
# --------------------------------------------------

positive_sales = df[
    (df["Item_Category"] == "product")
    & (df["Transaction_Status"] == "positive_transaction")
    & (df["Quantity"] > 0)
]

gross_sales = positive_sales["Line_Amount"].sum()

# --------------------------------------------------
# 4. CANCELLATION RECONCILIATION
# --------------------------------------------------

matched_value = recon["Matched_Value"].sum()
unmatched_value = recon["Unmatched_Value"].sum()

eligible_cancellation_value = (
    matched_value + unmatched_value
)

eligible_cancellations = df[
    (df["Transaction_Status"] == "cancellation")
    & (df["Item_Category"] == "product")
    & (df["Quantity"] < 0)
    & df["CustomerID"].notna()
]

excluded_cancellations = df[
    (df["Transaction_Status"] == "cancellation")
    & (df["Item_Category"] == "product")
    & (df["Quantity"] < 0)
    & df["CustomerID"].isna()
]

excluded_count = len(excluded_cancellations)
excluded_quantity = abs(excluded_cancellations["Quantity"].sum())
excluded_value = abs(excluded_cancellations["Line_Amount"].sum())

all_product_cancellation_value = (
    eligible_cancellation_value + excluded_value
)

# --------------------------------------------------
# 5. VALIDATION
# --------------------------------------------------

source_eligible_value = abs(
    eligible_cancellations["Line_Amount"].sum()
)

if abs(source_eligible_value - eligible_cancellation_value) > 0.01:
    raise ValueError(
        "Cancellation reconciliation does not match source transactions."
    )

if len(eligible_cancellations) != len(recon):
    raise ValueError(
        "Eligible cancellation row count does not match reconciliation."
    )

if len(excluded_cancellations) != 162:
    raise ValueError(
        "Excluded cancellation count differs from the audited count of 162."
    )

if abs(
    all_product_cancellation_value
    - abs(
        df[
            (df["Transaction_Status"] == "cancellation")
            & (df["Item_Category"] == "product")
            & (df["Quantity"] < 0)
        ]["Line_Amount"].sum()
    )
) > 0.01:
    raise ValueError("Total product cancellation value failed validation.")

# --------------------------------------------------
# 6. REVENUE SCENARIOS
# --------------------------------------------------

matched_adjusted_proxy = gross_sales - matched_value

all_eligible_adjusted_scenario = (
    gross_sales - eligible_cancellation_value
)

all_product_adjusted_scenario = (
    gross_sales - all_product_cancellation_value
)

scenarios = pd.DataFrame([
    {
        "Scenario": "Gross_Merchandise_Sales_Candidate",
        "Description": "Positive product sales before cancellation adjustments",
        "Value_GBP": gross_sales,
        "Interpretation": "Gross analytical sales baseline"
    },
    {
        "Scenario": "Matched_Cancellation_Adjusted_Proxy",
        "Description": "Gross sales less chronologically matched cancellation value",
        "Value_GBP": matched_adjusted_proxy,
        "Interpretation": "Primary analytical proxy; not audited net revenue"
    },
    {
        "Scenario": "All_Eligible_Cancellations_Deducted",
        "Description": "Gross sales less all eligible product cancellation value",
        "Value_GBP": all_eligible_adjusted_scenario,
        "Interpretation": "Conservative scenario; includes unmatched cancellations"
    },
    {
        "Scenario": "All_Product_Cancellations_Deducted",
        "Description": "Gross sales less all product cancellation value, including missing-customer records",
        "Value_GBP": all_product_adjusted_scenario,
        "Interpretation": "Full cancellation exposure scenario; not verified net revenue"
    }
])

SCENARIOS_PATH.parent.mkdir(parents=True, exist_ok=True)
REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

scenarios.to_csv(SCENARIOS_PATH, index=False)

# --------------------------------------------------
# 7. BUILD METHODOLOGY REPORT
# --------------------------------------------------

report = f"""# Revenue Calculation Methodology

## 1. Objective

This document defines the analytical approach used to calculate
merchandise sales and investigate cancellation effects in the
Online Retail dataset.

All monetary values are expressed in GBP.

## 2. Gross Merchandise Sales

Gross merchandise sales candidate includes records satisfying
all of the following:

- Item_Category = product
- Transaction_Status = positive_transaction
- Quantity > 0

Line Amount is calculated as Quantity multiplied by UnitPrice.

**Positive product sales rows:** {len(positive_sales):,}

**Gross merchandise sales candidate:** £{gross_sales:,.2f}

This is an analytical gross sales measure, not audited accounting revenue.

## 3. Cancellation Reconciliation

Product cancellation records are identified using:

- Item_Category = product
- Transaction_Status = cancellation
- Quantity < 0

Chronological matching uses:

- CustomerID
- StockCode
- UnitPrice rounded to two decimal places
- Transaction chronology

A cancellation can consume only quantities available from earlier
recorded positive product sales. Later sales are not used to match
earlier cancellations.

### Reconciliation results

| Measure | Result |
|---|---:|
| Eligible cancellation lines | {len(recon):,} |
| Matched cancellation value | £{matched_value:,.2f} |
| Unmatched cancellation value | £{unmatched_value:,.2f} |
| Total eligible cancellation value | £{eligible_cancellation_value:,.2f} |
| Excluded lines with missing CustomerID | {excluded_count:,} |
| Excluded cancellation quantity | {excluded_quantity:,.0f} |
| Excluded cancellation value | £{excluded_value:,.2f} |

The eligible cancellation value agrees with the sum of matched and
unmatched values in the reconciliation output.

## 4. Revenue Scenarios

### Scenario A — Matched-cancellation-adjusted proxy

Gross merchandise sales less the value of cancellation quantities
matched against earlier available sales.

**Result: £{matched_adjusted_proxy:,.2f}**

This is the primary analytical proxy used in this project.
It is not verified accounting net revenue.

### Scenario B — All eligible cancellations deducted

Gross merchandise sales less all eligible product cancellation
values, including unmatched cancellation quantities.

**Result: £{all_eligible_adjusted_scenario:,.2f}**

This is a conservative analytical scenario. Unmatched cancellations
may not have a corresponding original sale in the available dataset.

### Scenario C — All product cancellations deducted

Gross merchandise sales less all product cancellation values,
including records excluded from matching because CustomerID is missing.

**Result: £{all_product_adjusted_scenario:,.2f}**

This scenario measures full observed cancellation exposure. It should
not be interpreted as verified net revenue.

## 5. Exclusions and Separate Transaction Categories

The merchandise sales calculation does not automatically include
or deduct the following categories:

- Shipping charges
- Discounts
- Manual adjustments
- Platform fees
- Financial adjustments
- Commissions
- Samples
- Gift vouchers
- Bad debt adjustments

These categories require separate business treatment before any
broader accounting or profitability measure is calculated.

## 6. Data Limitations

1. The dataset does not provide a verified original invoice reference
   for every cancellation.
2. Matching by customer, product, price and chronology is a
   diagnostic approximation, not proof of the original transaction.
3. Some cancellation records have missing CustomerID values and
   cannot participate in customer-level reconciliation.
4. Future purchases are never treated as valid matches for earlier
   cancellations.
5. The dataset does not provide all information required to establish
   audited net revenue, taxes, settlement adjustments or profit.

## 7. Recommended KPI Naming

Use these labels in analytical reports and dashboards:

- Gross Merchandise Sales
- Matched Cancellation Value
- Unmatched Cancellation Exposure
- Matched-Cancellation-Adjusted Sales Proxy
- Excluded Cancellation Exposure

Avoid presenting the analytical proxy as audited net revenue.

## 8. Validation

The report generator checks that:

- Eligible cancellation row count agrees with the reconciliation file.
- Matched plus unmatched cancellation value agrees with eligible
  source cancellation value.
- Excluded missing-customer cancellation count agrees with the
  audited count.
- Total product cancellation value reconciles with eligible and
  excluded cancellation values.

All validation checks passed if this report is generated successfully.

---
Generated from the processed transaction and cancellation
reconciliation datasets.
"""

REPORT_PATH.write_text(report, encoding="utf-8")

# --------------------------------------------------
# 8. DISPLAY RESULTS
# --------------------------------------------------

print("\nREVENUE SCENARIOS")
print("-" * 65)
print(scenarios.to_string(index=False))

print("\nVALIDATION")
print("-" * 65)
print("Eligible cancellation lines:", len(recon))
print("Excluded missing-customer lines:", excluded_count)
print("Eligible cancellation value:", round(eligible_cancellation_value, 2))
print("Source eligible cancellation value:", round(source_eligible_value, 2))
print("All checks passed.")

print("\nGENERATED FILES")
print(REPORT_PATH)
print(SCENARIOS_PATH)

print("\nRevenue methodology generation completed.")
