from sqlalchemy import CheckConstraint, Float, Numeric, UniqueConstraint
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from app.db.models import (
    UNKNOWN_CUSTOMER_KEY,
    UNKNOWN_CUSTOMER_LABEL,
    Base,
    DimCountry,
    DimCustomer,
    DimDate,
    DimProduct,
    FactCancellationReconciliation,
    FactSales,
)

EXPECTED_TABLES = {
    "dim_customer",
    "dim_product",
    "dim_country",
    "dim_date",
    "fact_sales",
    "fact_cancellation_reconciliation",
}


def _table_columns(table_name: str) -> set[str]:
    return set(Base.metadata.tables[table_name].columns.keys())


def _primary_key_columns(table_name: str) -> list[str]:
    return [col.name for col in Base.metadata.tables[table_name].primary_key.columns]


def _foreign_keys(table_name: str) -> dict[str, str]:
    table = Base.metadata.tables[table_name]
    return {
        fk.parent.name: fk.target_fullname
        for fk in table.foreign_keys
    }


def _unique_constraint_columns(table_name: str) -> dict[str, tuple[str, ...]]:
    table = Base.metadata.tables[table_name]
    return {
        constraint.name: tuple(col.name for col in constraint.columns)
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    }


def _check_constraints(table_name: str) -> dict[str, str]:
    table = Base.metadata.tables[table_name]
    return {
        constraint.name: str(constraint.sqltext)
        for constraint in table.constraints
        if isinstance(constraint, CheckConstraint)
    }


def _index_columns(table_name: str) -> dict[str, tuple[str, ...]]:
    table = Base.metadata.tables[table_name]
    return {
        index.name: tuple(col.name for col in index.columns)
        for index in table.indexes
    }


def test_all_six_tables_registered_in_metadata():
    assert set(Base.metadata.tables.keys()) == EXPECTED_TABLES


def test_expected_columns_and_primary_keys():
    assert _table_columns("dim_customer") == {
        "customer_key",
        "source_customer_id",
        "customer_label",
    }
    assert _primary_key_columns("dim_customer") == ["customer_key"]

    assert _table_columns("dim_product") == {
        "product_key",
        "stock_code",
        "primary_description",
    }
    assert _primary_key_columns("dim_product") == ["product_key"]

    assert _table_columns("dim_country") == {
        "country_key",
        "country_name",
    }
    assert _primary_key_columns("dim_country") == ["country_key"]

    assert _table_columns("dim_date") == {
        "date_key",
        "full_date",
        "year",
        "month",
        "month_name",
        "quarter",
        "year_month",
    }
    assert _primary_key_columns("dim_date") == ["date_key"]
    assert Base.metadata.tables["dim_date"].columns["date_key"].autoincrement is False

    assert _table_columns("fact_sales") == {
        "sales_key",
        "invoice_no",
        "invoice_datetime",
        "date_key",
        "customer_key",
        "product_key",
        "country_key",
        "source_description",
        "quantity",
        "unit_price",
        "line_amount",
    }
    assert _primary_key_columns("fact_sales") == ["sales_key"]

    assert _table_columns("fact_cancellation_reconciliation") == {
        "reconciliation_key",
        "cancellation_invoice",
        "cancellation_datetime",
        "date_key",
        "customer_key",
        "product_key",
        "unit_price",
        "cancellation_quantity",
        "matched_quantity",
        "unmatched_quantity",
        "matched_value",
        "unmatched_value",
        "reconciliation_status",
    }
    assert _primary_key_columns("fact_cancellation_reconciliation") == [
        "reconciliation_key"
    ]


def test_unknown_customer_and_nullability_rules():
    assert UNKNOWN_CUSTOMER_KEY == 0
    assert UNKNOWN_CUSTOMER_LABEL == "Unknown Customer"

    dim_customer = Base.metadata.tables["dim_customer"]
    assert dim_customer.columns["source_customer_id"].nullable is True
    assert dim_customer.columns["customer_label"].nullable is False

    dim_product = Base.metadata.tables["dim_product"]
    assert dim_product.columns["stock_code"].nullable is False
    assert dim_product.columns["primary_description"].nullable is True

    fact_sales = Base.metadata.tables["fact_sales"]
    assert fact_sales.columns["source_description"].nullable is True
    assert fact_sales.columns["customer_key"].nullable is False


def test_foreign_key_relationships():
    assert _foreign_keys("fact_sales") == {
        "date_key": "dim_date.date_key",
        "customer_key": "dim_customer.customer_key",
        "product_key": "dim_product.product_key",
        "country_key": "dim_country.country_key",
    }
    assert _foreign_keys("fact_cancellation_reconciliation") == {
        "date_key": "dim_date.date_key",
        "customer_key": "dim_customer.customer_key",
        "product_key": "dim_product.product_key",
    }

    assert FactSales.customer.property.mapper.class_ is DimCustomer
    assert FactSales.product.property.mapper.class_ is DimProduct
    assert FactSales.country.property.mapper.class_ is DimCountry
    assert FactSales.date_dim.property.mapper.class_ is DimDate

    assert FactCancellationReconciliation.customer.property.mapper.class_ is DimCustomer
    assert FactCancellationReconciliation.product.property.mapper.class_ is DimProduct
    assert FactCancellationReconciliation.date_dim.property.mapper.class_ is DimDate


def test_unique_constraints():
    assert _unique_constraint_columns("dim_customer") == {
        "uq_dim_customer_source_customer_id": ("source_customer_id",),
    }
    assert _unique_constraint_columns("dim_product") == {
        "uq_dim_product_stock_code": ("stock_code",),
    }
    assert _unique_constraint_columns("dim_country") == {
        "uq_dim_country_country_name": ("country_name",),
    }
    assert _unique_constraint_columns("dim_date") == {
        "uq_dim_date_full_date": ("full_date",),
    }


def test_check_constraints():
    date_checks = _check_constraints("dim_date")
    assert "ck_dim_date_month_range" in date_checks
    assert "month >= 1 AND month <= 12" in date_checks["ck_dim_date_month_range"]

    sales_checks = _check_constraints("fact_sales")
    assert sales_checks == {
        "ck_fact_sales_quantity_positive": "quantity > 0",
        "ck_fact_sales_unit_price_positive": "unit_price > 0",
        "ck_fact_sales_line_amount_positive": "line_amount > 0",
    }

    recon_checks = _check_constraints("fact_cancellation_reconciliation")
    assert recon_checks["ck_fact_cancel_recon_unit_price_positive"] == "unit_price > 0"
    assert (
        recon_checks["ck_fact_cancel_recon_cancel_qty_positive"]
        == "cancellation_quantity > 0"
    )
    assert (
        recon_checks["ck_fact_cancel_recon_matched_qty_nonneg"]
        == "matched_quantity >= 0"
    )
    assert (
        recon_checks["ck_fact_cancel_recon_unmatched_qty_nonneg"]
        == "unmatched_quantity >= 0"
    )
    assert (
        recon_checks["ck_fact_cancel_recon_qty_balance"]
        == "matched_quantity + unmatched_quantity = cancellation_quantity"
    )
    assert (
        recon_checks["ck_fact_cancel_recon_matched_val_nonneg"]
        == "matched_value >= 0"
    )
    assert (
        recon_checks["ck_fact_cancel_recon_unmatched_val_nonneg"]
        == "unmatched_value >= 0"
    )
    status_sql = recon_checks["ck_fact_cancel_recon_status_valid"]
    assert "fully_matched" in status_sql
    assert "partially_matched" in status_sql
    assert "unmatched" in status_sql


def test_financial_columns_use_numeric_not_float():
    financial_columns = [
        ("fact_sales", "unit_price", 12, 4),
        ("fact_sales", "line_amount", 14, 4),
        ("fact_cancellation_reconciliation", "unit_price", 12, 4),
        ("fact_cancellation_reconciliation", "matched_value", 14, 4),
        ("fact_cancellation_reconciliation", "unmatched_value", 14, 4),
    ]

    for table_name, col_name, expected_precision, expected_scale in financial_columns:
        col_type = Base.metadata.tables[table_name].columns[col_name].type
        assert isinstance(col_type, Numeric)
        assert not isinstance(col_type, Float)
        assert col_type.precision == expected_precision
        assert col_type.scale == expected_scale


def test_indexes_exist_on_expected_columns():
    assert _index_columns("fact_sales") == {
        "ix_fact_sales_invoice_no": ("invoice_no",),
        "ix_fact_sales_date_key": ("date_key",),
        "ix_fact_sales_customer_key": ("customer_key",),
        "ix_fact_sales_product_key": ("product_key",),
        "ix_fact_sales_country_key": ("country_key",),
    }
    assert _index_columns("fact_cancellation_reconciliation") == {
        "ix_fact_cancel_recon_invoice": ("cancellation_invoice",),
        "ix_fact_cancel_recon_date_key": ("date_key",),
        "ix_fact_cancel_recon_customer_key": ("customer_key",),
        "ix_fact_cancel_recon_product_key": ("product_key",),
        "ix_fact_cancel_recon_status": ("reconciliation_status",),
    }


def test_metadata_compiles_for_postgresql_without_connection():
    dialect = postgresql.dialect()
    compiled_statements: list[str] = []

    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=dialect))
        assert f"CREATE TABLE {table.name}" in ddl
        compiled_statements.append(ddl)

        for index in table.indexes:
            idx_ddl = str(CreateIndex(index).compile(dialect=dialect))
            assert f"CREATE INDEX {index.name}" in idx_ddl
            compiled_statements.append(idx_ddl)

    combined = "\n".join(compiled_statements)
    assert "NUMERIC(12, 4)" in combined
    assert "NUMERIC(14, 4)" in combined
    assert "FOREIGN KEY(date_key) REFERENCES dim_date (date_key)" in combined
    assert "FOREIGN KEY(customer_key) REFERENCES dim_customer (customer_key)" in combined
    assert "matched_quantity + unmatched_quantity = cancellation_quantity" in combined
