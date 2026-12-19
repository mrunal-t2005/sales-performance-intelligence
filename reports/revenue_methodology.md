# Revenue Calculation Methodology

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

**Positive product sales rows:** 522,540

**Gross merchandise sales candidate:** £10,247,219.32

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
| Eligible cancellation lines | 8,506 |
| Matched cancellation value | £442,344.13 |
| Unmatched cancellation value | £29,406.58 |
| Total eligible cancellation value | £471,750.71 |
| Excluded lines with missing CustomerID | 162 |
| Excluded cancellation quantity | 2,306 |
| Excluded cancellation value | £4,150.45 |

The eligible cancellation value agrees with the sum of matched and
unmatched values in the reconciliation output.

## 4. Revenue Scenarios

### Scenario A — Matched-cancellation-adjusted proxy

Gross merchandise sales less the value of cancellation quantities
matched against earlier available sales.

**Result: £9,804,875.19**

This is the primary analytical proxy used in this project.
It is not verified accounting net revenue.

### Scenario B — All eligible cancellations deducted

Gross merchandise sales less all eligible product cancellation
values, including unmatched cancellation quantities.

**Result: £9,775,468.61**

This is a conservative analytical scenario. Unmatched cancellations
may not have a corresponding original sale in the available dataset.

### Scenario C — All product cancellations deducted

Gross merchandise sales less all product cancellation values,
including records excluded from matching because CustomerID is missing.

**Result: £9,771,318.16**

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
