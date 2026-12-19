"""SQLAlchemy 2.0 ORM models for the Sales Performance analytical database.

Design notes
------------
- Star schema with four dimensions (``dim_customer``, ``dim_product``,
  ``dim_country``, ``dim_date``) and two fact tables (``fact_sales`` and
  ``fact_cancellation_reconciliation``).
- No tables are created automatically; this module defines declarative metadata
  only and never imports the engine or calls ``Base.metadata.create_all()``.
- ``Unknown Customer`` handling: sales rows with missing ``CustomerID`` map to a
  dedicated dimension member with surrogate key ``UNKNOWN_CUSTOMER_KEY = 0``,
  ``source_customer_id = NULL``, and ``customer_label = "Unknown Customer"``.
  No synthetic source ``CustomerID`` is ever fabricated.
- Financial precision: monetary columns use ``Numeric(12, 4)`` for unit prices
  and ``Numeric(14, 4)`` for extended/reconciliation amounts (``Decimal``-backed)
  so sub-penny prices observed in the dataset (e.g., ``0.001`` for ``PADS``) are
  preserved without rounding to zero or introducing floating-point drift.
- Cancellation sign convention: ``data/processed/cancellation_reconciliation.csv``
  stores positive absolute quantities and non-negative monetary values. All
  quantity and value columns in ``fact_cancellation_reconciliation`` follow that
  same absolute-value convention, with check constraints enforcing
  ``matched_quantity + unmatched_quantity = cancellation_quantity``.
- Analytical caveat: ``fact_cancellation_reconciliation`` covers only eligible
  product cancellation lines with a known ``CustomerID`` (not the full
  cancellation ledger). Matched cancellation values are analytical diagnostic
  approximations, never audited or verified accounting net revenue.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

UNKNOWN_CUSTOMER_KEY = 0
UNKNOWN_CUSTOMER_LABEL = "Unknown Customer"

RECONCILIATION_STATUSES: tuple[str, ...] = (
    "fully_matched",
    "partially_matched",
    "unmatched",
)


class Base(DeclarativeBase):
    """Shared declarative base for all analytical ORM models."""


class DimCustomer(Base):
    """Customer dimension, including the reserved Unknown Customer member.

    Surrogate key ``0`` (``UNKNOWN_CUSTOMER_KEY``) is reserved for records where
    the source ``CustomerID`` is missing; ``source_customer_id`` remains
    ``NULL`` for that member. Identified customers receive positive surrogate
    keys (``>= 1``). This module does not seed any rows.
    """

    __tablename__ = "dim_customer"
    __table_args__ = (
        UniqueConstraint(
            "source_customer_id",
            name="uq_dim_customer_source_customer_id",
        ),
        {"comment": "Customer dimension including Unknown Customer (key=0)."},
    )

    customer_key: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        comment="Integer surrogate key; 0 is reserved for Unknown Customer.",
    )
    source_customer_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Original numeric CustomerID from source data; NULL for unknown.",
    )
    customer_label: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Display label (e.g., 'Customer 12346' or 'Unknown Customer').",
    )

    sales: Mapped[list["FactSales"]] = relationship(back_populates="customer")
    cancellation_reconciliations: Mapped[list["FactCancellationReconciliation"]] = (
        relationship(back_populates="customer")
    )


class DimProduct(Base):
    """Product dimension keyed by stock code.

    ``primary_description`` stores the canonical (modal) product description,
    while transaction-level original descriptions are preserved separately in
    ``fact_sales.source_description``. May be ``NULL`` for cancellation-only
    stock codes that do not appear in positive product sales.
    """

    __tablename__ = "dim_product"
    __table_args__ = (
        UniqueConstraint("stock_code", name="uq_dim_product_stock_code"),
        {"comment": "Product dimension keyed by normalized source StockCode."},
    )

    product_key: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        comment="Integer surrogate primary key.",
    )
    stock_code: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="Normalized unique source StockCode.",
    )
    primary_description: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Canonical product description; distinct from source_description.",
    )

    sales: Mapped[list["FactSales"]] = relationship(back_populates="product")
    cancellation_reconciliations: Mapped[list["FactCancellationReconciliation"]] = (
        relationship(back_populates="product")
    )


class DimCountry(Base):
    """Country dimension representing the customer shipping/billing country."""

    __tablename__ = "dim_country"
    __table_args__ = (
        UniqueConstraint("country_name", name="uq_dim_country_country_name"),
        {"comment": "Country dimension derived from source transactions."},
    )

    country_key: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        comment="Integer surrogate primary key.",
    )
    country_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Unique standardized country name.",
    )

    sales: Mapped[list["FactSales"]] = relationship(back_populates="country")


class DimDate(Base):
    """Calendar date dimension keyed by integer ``YYYYMMDD``."""

    __tablename__ = "dim_date"
    __table_args__ = (
        UniqueConstraint("full_date", name="uq_dim_date_full_date"),
        CheckConstraint("month >= 1 AND month <= 12", name="ck_dim_date_month_range"),
        {"comment": "Calendar date dimension keyed by YYYYMMDD integer."},
    )

    date_key: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=False,
        comment="Calendar date key in YYYYMMDD integer format.",
    )
    full_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Calendar date value.",
    )
    year: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Four-digit calendar year.",
    )
    month: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Calendar month number (1-12).",
    )
    month_name: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="Full English month name (e.g., 'December').",
    )
    quarter: Mapped[str] = mapped_column(
        String(6),
        nullable=False,
        comment="Year-quarter label matching source CSV format (e.g., '2010Q4').",
    )
    year_month: Mapped[str] = mapped_column(
        String(7),
        nullable=False,
        comment="Year-month label in YYYY-MM format (e.g., '2010-12').",
    )

    sales: Mapped[list["FactSales"]] = relationship(back_populates="date_dim")
    cancellation_reconciliations: Mapped[list["FactCancellationReconciliation"]] = (
        relationship(back_populates="date_dim")
    )


class FactSales(Base):
    """Line-level positive merchandise product sales fact table.

    Corresponds to ``data/processed/analytics_sales_fact.csv`` (positive product
    transactions with ``Quantity > 0`` and ``Line_Amount > 0``). Sales with a
    missing source ``CustomerID`` reference ``DimCustomer`` with
    ``customer_key = UNKNOWN_CUSTOMER_KEY`` (``0``).
    """

    __tablename__ = "fact_sales"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_fact_sales_quantity_positive"),
        CheckConstraint("unit_price > 0", name="ck_fact_sales_unit_price_positive"),
        CheckConstraint("line_amount > 0", name="ck_fact_sales_line_amount_positive"),
        Index("ix_fact_sales_invoice_no", "invoice_no"),
        Index("ix_fact_sales_date_key", "date_key"),
        Index("ix_fact_sales_customer_key", "customer_key"),
        Index("ix_fact_sales_product_key", "product_key"),
        Index("ix_fact_sales_country_key", "country_key"),
        {"comment": "Positive product merchandise sales fact table (GBP)."},
    )

    sales_key: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        comment="Integer surrogate primary key.",
    )
    invoice_no: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="Source invoice number (non-unique across line items).",
    )
    invoice_datetime: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        nullable=False,
        comment="Naive source transaction timestamp from InvoiceDate.",
    )
    date_key: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("dim_date.date_key", name="fk_fact_sales_date_key"),
        nullable=False,
        comment="Foreign key to dim_date.",
    )
    customer_key: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("dim_customer.customer_key", name="fk_fact_sales_customer_key"),
        nullable=False,
        comment="Foreign key to dim_customer (0 for Unknown Customer).",
    )
    product_key: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("dim_product.product_key", name="fk_fact_sales_product_key"),
        nullable=False,
        comment="Foreign key to dim_product.",
    )
    country_key: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("dim_country.country_key", name="fk_fact_sales_country_key"),
        nullable=False,
        comment="Foreign key to dim_country.",
    )
    source_description: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Original transaction-level Description from source line item.",
    )
    quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Positive unit quantity sold.",
    )
    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 4),
        nullable=False,
        comment="Positive unit price in GBP (4 decimals to preserve 0.001).",
    )
    line_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 4),
        nullable=False,
        comment="Positive extended line amount in GBP (Quantity * UnitPrice).",
    )

    date_dim: Mapped["DimDate"] = relationship(back_populates="sales")
    customer: Mapped["DimCustomer"] = relationship(back_populates="sales")
    product: Mapped["DimProduct"] = relationship(back_populates="sales")
    country: Mapped["DimCountry"] = relationship(back_populates="sales")


class FactCancellationReconciliation(Base):
    """Eligible product cancellation chronological reconciliation fact table.

    Corresponds to ``data/processed/cancellation_reconciliation.csv``, which
    evaluates only product cancellation lines with a known ``CustomerID`` (not
    the entire cancellation ledger).

    Sign convention:
        Source reconciliation quantities and monetary values are stored as
        **positive absolute values** (``cancellation_quantity > 0``,
        ``matched_quantity >= 0``, ``unmatched_quantity >= 0``,
        ``matched_value >= 0``, ``unmatched_value >= 0``). Matched plus
        unmatched quantity always equals ``cancellation_quantity``.

    Analytical caveat:
        Matched cancellation amounts are chronological diagnostic estimates,
        not verified or audited accounting net revenue.
    """

    __tablename__ = "fact_cancellation_reconciliation"
    __table_args__ = (
        CheckConstraint(
            "unit_price > 0",
            name="ck_fact_cancel_recon_unit_price_positive",
        ),
        CheckConstraint(
            "cancellation_quantity > 0",
            name="ck_fact_cancel_recon_cancel_qty_positive",
        ),
        CheckConstraint(
            "matched_quantity >= 0",
            name="ck_fact_cancel_recon_matched_qty_nonneg",
        ),
        CheckConstraint(
            "unmatched_quantity >= 0",
            name="ck_fact_cancel_recon_unmatched_qty_nonneg",
        ),
        CheckConstraint(
            "matched_quantity + unmatched_quantity = cancellation_quantity",
            name="ck_fact_cancel_recon_qty_balance",
        ),
        CheckConstraint(
            "matched_value >= 0",
            name="ck_fact_cancel_recon_matched_val_nonneg",
        ),
        CheckConstraint(
            "unmatched_value >= 0",
            name="ck_fact_cancel_recon_unmatched_val_nonneg",
        ),
        CheckConstraint(
            "reconciliation_status IN ('fully_matched', 'partially_matched', 'unmatched')",
            name="ck_fact_cancel_recon_status_valid",
        ),
        Index("ix_fact_cancel_recon_invoice", "cancellation_invoice"),
        Index("ix_fact_cancel_recon_date_key", "date_key"),
        Index("ix_fact_cancel_recon_customer_key", "customer_key"),
        Index("ix_fact_cancel_recon_product_key", "product_key"),
        Index("ix_fact_cancel_recon_status", "reconciliation_status"),
        {
            "comment": (
                "Eligible product cancellation reconciliation fact table using "
                "positive absolute quantities (analytical proxy, not audited revenue)."
            )
        },
    )

    reconciliation_key: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        comment="Integer surrogate primary key.",
    )
    cancellation_invoice: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="Source cancellation invoice number (typically 'C'-prefixed).",
    )
    cancellation_datetime: Mapped[datetime] = mapped_column(
        DateTime(timezone=False),
        nullable=False,
        comment="Naive source timestamp from Cancellation_Date.",
    )
    date_key: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("dim_date.date_key", name="fk_fact_cancel_recon_date_key"),
        nullable=False,
        comment="Foreign key to dim_date.",
    )
    customer_key: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("dim_customer.customer_key", name="fk_fact_cancel_recon_customer_key"),
        nullable=False,
        comment="Foreign key to dim_customer (eligible known customers).",
    )
    product_key: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("dim_product.product_key", name="fk_fact_cancel_recon_product_key"),
        nullable=False,
        comment="Foreign key to dim_product.",
    )
    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 4),
        nullable=False,
        comment="Positive unit price in GBP (consistent with fact_sales).",
    )
    cancellation_quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Absolute positive cancelled unit quantity.",
    )
    matched_quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Absolute quantity matched to earlier positive product sales.",
    )
    unmatched_quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Absolute quantity with no earlier available matching sale.",
    )
    matched_value: Mapped[Decimal] = mapped_column(
        Numeric(14, 4),
        nullable=False,
        comment="Absolute matched cancellation value in GBP (diagnostic proxy).",
    )
    unmatched_value: Mapped[Decimal] = mapped_column(
        Numeric(14, 4),
        nullable=False,
        comment="Absolute unmatched cancellation exposure in GBP.",
    )
    reconciliation_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="Status: 'fully_matched', 'partially_matched', or 'unmatched'.",
    )

    date_dim: Mapped["DimDate"] = relationship(
        back_populates="cancellation_reconciliations"
    )
    customer: Mapped["DimCustomer"] = relationship(
        back_populates="cancellation_reconciliations"
    )
    product: Mapped["DimProduct"] = relationship(
        back_populates="cancellation_reconciliations"
    )
