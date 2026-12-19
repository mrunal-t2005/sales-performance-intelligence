# Analytical Database Schema

This document describes the PostgreSQL star-schema ORM models defined in [`backend/app/db/models.py`](../backend/app/db/models.py) for the **Sales Performance & Revenue Intelligence Dashboard**.

> **Status:** Declarative SQLAlchemy 2.0 metadata only. No tables have been created, no migrations have been run, and no data has been seeded.

---

## 1. Star-Schema Overview

The analytical database uses a **star schema** with **four shared dimension tables** and **two fact tables**:

- **Dimensions:** `dim_customer`, `dim_product`, `dim_country`, `dim_date`
- **Facts:**
  - `fact_sales` — line-level positive merchandise product sales derived from `data/processed/analytics_sales_fact.csv` (522,540 rows; GBP).
  - `fact_cancellation_reconciliation` — line-level chronological reconciliation of eligible product cancellations with a known `CustomerID`, derived from `data/processed/cancellation_reconciliation.csv` (8,506 rows; GBP).

Separating positive sales from cancellation reconciliation avoids double-counting or mixing incompatible grains while keeping descriptive attributes (customers, products, countries, calendar dates) consistent across dashboards and SQL aggregations.

### Entity-Relationship Diagram

```mermaid
erDiagram
    DIM_CUSTOMER {
        integer customer_key PK "0 reserved for Unknown Customer"
        integer source_customer_id UK "Nullable; NULL for Unknown Customer"
        varchar(100) customer_label "NOT NULL"
    }

    DIM_PRODUCT {
        integer product_key PK
        varchar(32) stock_code UK "NOT NULL"
        varchar(255) primary_description "Nullable canonical description"
    }

    DIM_COUNTRY {
        integer country_key PK
        varchar(100) country_name UK "NOT NULL"
    }

    DIM_DATE {
        integer date_key PK "YYYYMMDD"
        date full_date UK "NOT NULL"
        integer year "NOT NULL"
        integer month "NOT NULL (1-12)"
        varchar(20) month_name "NOT NULL"
        varchar(6) quarter "NOT NULL (e.g. 2010Q4)"
        varchar(7) year_month "NOT NULL (YYYY-MM)"
    }

    FACT_SALES {
        integer sales_key PK
        varchar(20) invoice_no "NOT NULL, indexed"
        timestamp invoice_datetime "NOT NULL (naive)"
        integer date_key FK "NOT NULL, indexed"
        integer customer_key FK "NOT NULL, indexed"
        integer product_key FK "NOT NULL, indexed"
        integer country_key FK "NOT NULL, indexed"
        varchar(255) source_description "Nullable line-level text"
        integer quantity "NOT NULL (> 0)"
        numeric(12_4) unit_price "NOT NULL (> 0)"
        numeric(14_4) line_amount "NOT NULL (> 0)"
    }

    FACT_CANCELLATION_RECONCILIATION {
        integer reconciliation_key PK
        varchar(20) cancellation_invoice "NOT NULL, indexed"
        timestamp cancellation_datetime "NOT NULL (naive)"
        integer date_key FK "NOT NULL, indexed"
        integer customer_key FK "NOT NULL, indexed"
        integer product_key FK "NOT NULL, indexed"
        numeric(12_4) unit_price "NOT NULL (> 0)"
        integer cancellation_quantity "NOT NULL (> 0, abs)"
        integer matched_quantity "NOT NULL (>= 0, abs)"
        integer unmatched_quantity "NOT NULL (>= 0, abs)"
        numeric(14_4) matched_value "NOT NULL (>= 0, abs)"
        numeric(14_4) unmatched_value "NOT NULL (>= 0, abs)"
        varchar(32) reconciliation_status "NOT NULL, indexed"
    }

    DIM_CUSTOMER ||--o{ FACT_SALES : "places"
    DIM_PRODUCT ||--o{ FACT_SALES : "sold in"
    DIM_COUNTRY ||--o{ FACT_SALES : "billed/shipped to"
    DIM_DATE ||--o{ FACT_SALES : "occurs on"

    DIM_CUSTOMER ||--o{ FACT_CANCELLATION_RECONCILIATION : "cancels"
    DIM_PRODUCT ||--o{ FACT_CANCELLATION_RECONCILIATION : "cancelled in"
    DIM_DATE ||--o{ FACT_CANCELLATION_RECONCILIATION : "recorded on"
```

---

## 2. Table Specifications

### 2.1 `dim_customer` — Customer Dimension

Stores unique customer entities across both fact tables, plus one reserved member for sales missing a source `CustomerID`.

| Column | PostgreSQL Type | Nullable | Keys / Constraints | Description |
|---|---|---|---|---|
| `customer_key` | `INTEGER` | No | `PK` | Surrogate key; `0` reserved for Unknown Customer |
| `source_customer_id` | `INTEGER` | Yes | `UQ` (`uq_dim_customer_source_customer_id`) | Original numeric `CustomerID` from source data; `NULL` for Unknown Customer |
| `customer_label` | `VARCHAR(100)` | No | — | Display label (e.g., `Customer 12346`, `Unknown Customer`) |

---

### 2.2 `dim_product` — Product Dimension

Stores normalized product stock codes and their canonical (modal) description.

| Column | PostgreSQL Type | Nullable | Keys / Constraints | Description |
|---|---|---|---|---|
| `product_key` | `INTEGER` | No | `PK` | Surrogate key |
| `stock_code` | `VARCHAR(32)` | No | `UQ` (`uq_dim_product_stock_code`) | Unique normalized source `StockCode` |
| `primary_description` | `VARCHAR(255)` | Yes | — | Canonical product description; nullable for cancellation-only stock codes |

**Canonical vs. source descriptions:** In `analytics_sales_fact.csv`, 217 stock codes appear with 2–4 different `Description` strings. `dim_product.primary_description` stores one canonical label per product for reporting, while `fact_sales.source_description` preserves the exact transaction-level text.

---

### 2.3 `dim_country` — Country Dimension

Stores standardized country names appearing in sales transactions (38 countries in the processed dataset).

| Column | PostgreSQL Type | Nullable | Keys / Constraints | Description |
|---|---|---|---|---|
| `country_key` | `INTEGER` | No | `PK` | Surrogate key |
| `country_name` | `VARCHAR(100)` | No | `UQ` (`uq_dim_country_country_name`) | Standardized unique country name |

---

### 2.4 `dim_date` — Calendar Date Dimension

Calendar lookup table enabling consistent monthly, quarterly, and daily grouping across both fact tables (spanning `2010-12-01` to `2011-12-09` in the current dataset).

| Column | PostgreSQL Type | Nullable | Keys / Constraints | Description |
|---|---|---|---|---|
| `date_key` | `INTEGER` | No | `PK` (no autoincrement) | Integer date key in `YYYYMMDD` format (e.g., `20101201`) |
| `full_date` | `DATE` | No | `UQ` (`uq_dim_date_full_date`) | Calendar date |
| `year` | `INTEGER` | No | — | Four-digit year |
| `month` | `INTEGER` | No | `CHECK (month >= 1 AND month <= 12)` (`ck_dim_date_month_range`) | Calendar month number (1–12) |
| `month_name` | `VARCHAR(20)` | No | — | Full English month name (e.g., `December`) |
| `quarter` | `VARCHAR(6)` | No | — | Year-quarter label matching the source CSV (e.g., `2010Q4`) |
| `year_month` | `VARCHAR(7)` | No | — | Year-month label in `YYYY-MM` format (e.g., `2010-12`) |

---

### 2.5 `fact_sales` — Merchandise Sales Fact Table

Line-level positive product merchandise sales matching `data/processed/analytics_sales_fact.csv` (`Item_Category = 'product'`, `Transaction_Status = 'positive_transaction'`, `Quantity > 0`, `Line_Amount > 0`).

| Column | PostgreSQL Type | Nullable | Keys / Indexes / Constraints | Description |
|---|---|---|---|---|
| `sales_key` | `INTEGER` | No | `PK` | Surrogate primary key |
| `invoice_no` | `VARCHAR(20)` | No | `IX` (`ix_fact_sales_invoice_no`) | Source invoice number (non-unique across lines) |
| `invoice_datetime` | `TIMESTAMP WITHOUT TIME ZONE` | No | — | Naive local timestamp from `InvoiceDate` |
| `date_key` | `INTEGER` | No | `FK -> dim_date.date_key`, `IX` | Date dimension foreign key |
| `customer_key` | `INTEGER` | No | `FK -> dim_customer.customer_key`, `IX` | Customer dimension foreign key (`0` for Unknown Customer) |
| `product_key` | `INTEGER` | No | `FK -> dim_product.product_key`, `IX` | Product dimension foreign key |
| `country_key` | `INTEGER` | No | `FK -> dim_country.country_key`, `IX` | Country dimension foreign key |
| `source_description` | `VARCHAR(255)` | Yes | — | Original line-level `Description` |
| `quantity` | `INTEGER` | No | `CHECK (quantity > 0)` | Positive unit quantity sold |
| `unit_price` | `NUMERIC(12, 4)` | No | `CHECK (unit_price > 0)` | Positive unit price in GBP |
| `line_amount` | `NUMERIC(14, 4)` | No | `CHECK (line_amount > 0)` | Positive extended line amount in GBP |

---

### 2.6 `fact_cancellation_reconciliation` — Cancellation Reconciliation Fact Table

Stores chronological reconciliation results for **eligible product cancellation lines with a known `CustomerID`** (`data/processed/cancellation_reconciliation.csv`, 8,506 rows). This table is **not** the entire cancellation ledger (for example, 162 product cancellation lines missing `CustomerID` and non-merchandise cancellations such as postage or fees are excluded from customer-level matching).

| Column | PostgreSQL Type | Nullable | Keys / Indexes / Constraints | Description |
|---|---|---|---|---|
| `reconciliation_key` | `INTEGER` | No | `PK` | Surrogate primary key |
| `cancellation_invoice` | `VARCHAR(20)` | No | `IX` (`ix_fact_cancel_recon_invoice`) | Source cancellation invoice number (`C`-prefixed) |
| `cancellation_datetime` | `TIMESTAMP WITHOUT TIME ZONE` | No | — | Naive local timestamp from `Cancellation_Date` |
| `date_key` | `INTEGER` | No | `FK -> dim_date.date_key`, `IX` | Date dimension foreign key |
| `customer_key` | `INTEGER` | No | `FK -> dim_customer.customer_key`, `IX` | Customer dimension foreign key |
| `product_key` | `INTEGER` | No | `FK -> dim_product.product_key`, `IX` | Product dimension foreign key |
| `unit_price` | `NUMERIC(12, 4)` | No | `CHECK (unit_price > 0)` | Positive unit price in GBP |
| `cancellation_quantity` | `INTEGER` | No | `CHECK (cancellation_quantity > 0)` | Absolute cancelled quantity |
| `matched_quantity` | `INTEGER` | No | `CHECK (matched_quantity >= 0)` | Absolute quantity matched to earlier sales |
| `unmatched_quantity` | `INTEGER` | No | `CHECK (unmatched_quantity >= 0)` | Absolute quantity without earlier matching sales |
| `matched_value` | `NUMERIC(14, 4)` | No | `CHECK (matched_value >= 0)` | Absolute matched value in GBP (diagnostic proxy) |
| `unmatched_value` | `NUMERIC(14, 4)` | No | `CHECK (unmatched_value >= 0)` | Absolute unmatched exposure in GBP |
| `reconciliation_status` | `VARCHAR(32)` | No | `IX`, `CHECK (reconciliation_status IN ('fully_matched', 'partially_matched', 'unmatched'))` | Reconciliation status |

**Row-level quantity balance constraint:**
`matched_quantity + unmatched_quantity = cancellation_quantity` (`ck_fact_cancel_recon_qty_balance`).

Verified against `data/processed/cancellation_reconciliation.csv`:
- `fully_matched`: 7,085 rows
- `unmatched`: 1,364 rows
- `partially_matched`: 57 rows
- Max `|(Matched_Quantity + Unmatched_Quantity) - Cancellation_Quantity|`: `0`

---

## 3. Key Design Decisions

### 3.1 Unknown Customer Handling
- In `analytics_sales_fact.csv`, **131,387 rows** (25.1%) have a missing `CustomerID`.
- Rather than dropping those rows or fabricating a synthetic `CustomerID`, they reference a single reserved `dim_customer` row:
  - `customer_key = 0` (`UNKNOWN_CUSTOMER_KEY`)
  - `source_customer_id = NULL`
  - `customer_label = 'Unknown Customer'` (`UNKNOWN_CUSTOMER_LABEL`)
- Identified customers receive positive surrogate keys (`>= 1`).
- Using `customer_key = 0` preserves referential integrity (`fact_sales.customer_key` remains `NOT NULL`) and avoids collisions with PostgreSQL sequence/identity keys starting at `1`.
- Because PostgreSQL `UNIQUE` constraints permit multiple `NULL` values by default, the future ETL pipeline should explicitly enforce inserting only one `Unknown Customer` row at `customer_key = 0`.

### 3.2 Financial Precision (`NUMERIC` instead of `FLOAT`)
- All monetary columns use SQLAlchemy `Numeric` (`Decimal`-backed), never `Float`:
  - `unit_price`: `NUMERIC(12, 4)`
  - `line_amount`, `matched_value`, `unmatched_value`: `NUMERIC(14, 4)`
- **Why 4 decimal places?** Profiling `analytics_sales_fact.csv` revealed 3 `PADS` transactions with `UnitPrice = 0.001` and `Line_Amount = 0.001`. A `NUMERIC(12, 2)` or `NUMERIC(14, 2)` column would silently round those to `0.00` and violate the `> 0` check constraints.
- **CSV float noise:** The processed CSVs contain minor IEEE-754 representation artifacts (e.g., `15.299999999999999`, `3314.9999999999995`). During ETL loading, convert values using `Decimal` with explicit rounding to avoid persisting floating-point noise.

### 3.3 Cancellation Quantity Sign Convention & Analytical Caveat
- In `data/processed/cancellation_reconciliation.csv`, quantities and values are stored as **positive absolute numbers** (`Cancellation_Quantity >= 1`, `Matched_Quantity >= 0`, `Unmatched_Quantity >= 0`, `Matched_Value >= 0`, `Unmatched_Value >= 0`).
- `fact_cancellation_reconciliation` follows this same **positive absolute-value convention**, enforced by database check constraints. Any SQL query computing a matched-cancellation-adjusted proxy must explicitly subtract `matched_value` from `fact_sales.line_amount` (never add it).
- **Analytical caveat:** Matched cancellation amounts are chronological diagnostic estimates based on `(CustomerID, StockCode, rounded UnitPrice, timestamp)`. They must **never** be labelled as verified or audited accounting net revenue.

### 3.4 Naive Timestamps
- Source `InvoiceDate` and `Cancellation_Date` strings (e.g., `2010-12-01 08:26:00`) carry no timezone offset. Both datetime columns therefore use `TIMESTAMP WITHOUT TIME ZONE` rather than fabricating UTC offsets.

### 3.5 ETL Dimension Population Note
- Profiling the two processed CSVs shows **28 customers** and **14 stock codes** present in `cancellation_reconciliation.csv` that do not appear in `analytics_sales_fact.csv`.
- When building the future ETL loader, populate `dim_customer` and `dim_product` from the **union** of both CSVs so every foreign key in `fact_cancellation_reconciliation` resolves cleanly. Those 14 cancellation-only products may legitimately have `primary_description = NULL` unless enriched from `classified_transactions.csv`.
