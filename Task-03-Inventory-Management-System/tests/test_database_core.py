"""Stage 2 tests for the database, transaction and money layers.

These tests intentionally use a minimal Flask application instead of the full
route layer, so the persistence layer can be verified independently.
"""

from decimal import Decimal

import pytest

import database
from money import quantize_money


def create_category(name="Electronics"):
    return database.create_category(name, "Test category")


def create_supplier(name="Acme Supplies"):
    return database.create_supplier(name, "sales@acme.test", "+94 11 234 5678", "Colombo")


def product_payload(category_id, supplier_id=None, sku="SKU-001", **overrides):
    data = {
        "product_name": "Wireless Keyboard",
        "sku": sku,
        "category_id": category_id,
        "supplier_id": supplier_id,
        "description": "Test product",
        "purchase_price": Decimal("10.50"),
        "selling_price": Decimal("15.00"),
        "minimum_stock": 3,
        "maximum_stock": 50,
    }
    data.update(overrides)
    return data


def movement_rows():
    return database.list_movements({}, page=1, per_page=100)[0]


# ---------------------------------------------------------------------------
# Schema and connections
# ---------------------------------------------------------------------------

def test_schema_initialises_and_foreign_keys_are_enabled(app_ctx):
    db = database.get_db()
    tables = {
        row["name"]
        for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    }
    assert {"categories", "suppliers", "products", "stock_movements"} <= tables
    assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1

    triggers = {
        row["name"]
        for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type = 'trigger'"
        ).fetchall()
    }
    assert "trg_stock_movements_no_update" in triggers
    assert "trg_stock_movements_no_delete" in triggers


def test_foreign_key_rejects_invalid_category(app_ctx):
    category_id = create_category()
    with database.transaction() as db:
        with pytest.raises(Exception):
            db.execute(
                """
                INSERT INTO products
                    (product_code, product_name, sku, category_id,
                     purchase_price, selling_price)
                VALUES ('PRD-9999', 'Bad Product', 'BAD-1', 999999, 1, 2)
                """
            )
    assert database.get_product(9999) is None
    assert database.get_category(category_id) is not None


# ---------------------------------------------------------------------------
# Categories and suppliers
# ---------------------------------------------------------------------------

def test_duplicate_category_name_is_case_insensitive(app_ctx):
    create_category("Electronics")
    with pytest.raises(database.DuplicateRecordError):
        create_category("electronics")


def test_category_and_supplier_crud(app_ctx):
    category_id = create_category("Office Supplies")
    supplier_id = create_supplier("Paper World")

    category = database.get_category(category_id)
    supplier = database.get_supplier(supplier_id)
    assert category["category_name"] == "Office Supplies"
    assert supplier["supplier_name"] == "Paper World"

    database.update_category(category_id, "Office Essentials", "Updated")
    database.update_supplier(supplier_id, "Paper World Ltd", "hello@paper.test")

    assert database.get_category(category_id)["category_name"] == "Office Essentials"
    assert database.get_supplier(supplier_id)["supplier_name"] == "Paper World Ltd"

    database.delete_supplier(supplier_id)
    database.delete_category(category_id)
    assert database.get_supplier(supplier_id) is None
    assert database.get_category(category_id) is None


# ---------------------------------------------------------------------------
# Product creation and opening stock
# ---------------------------------------------------------------------------

def test_product_creation_generates_code_and_opening_movement(app_ctx):
    category_id = create_category()
    supplier_id = create_supplier()
    product_id = database.create_product(
        product_payload(category_id, supplier_id), initial_stock=10
    )

    product = database.get_product(product_id)
    assert product["product_code"] == "PRD-0001"
    assert product["current_stock"] == 10
    assert product["stock_status"] == "in"
    assert product["purchase_price"] == Decimal("10.50")
    assert product["cost_value"] == Decimal("105.00")
    assert product["retail_value"] == Decimal("150.00")

    movements = movement_rows()
    assert len(movements) == 1
    opening = movements[0]
    assert opening["movement_type"] == "IN"
    assert opening["quantity"] == 10
    assert opening["previous_stock"] == 0
    assert opening["updated_stock"] == 10
    assert opening["reason"] == "Opening stock"
    assert opening["reference_number"] == "OPENING-PRD-0001"


def test_duplicate_sku_is_rejected_case_insensitively(app_ctx):
    category_id = create_category()
    database.create_product(product_payload(category_id, sku="ABC-100"), initial_stock=0)
    with pytest.raises(database.DuplicateRecordError):
        database.create_product(product_payload(category_id, sku="abc-100"), initial_stock=0)


def test_product_update_never_changes_current_stock(app_ctx):
    category_id = create_category()
    product_id = database.create_product(product_payload(category_id), initial_stock=7)
    database.update_product(
        product_id,
        product_payload(
            category_id,
            product_name="Updated Keyboard",
            purchase_price=Decimal("11.25"),
        ),
    )
    product = database.get_product(product_id)
    assert product["product_name"] == "Updated Keyboard"
    assert product["current_stock"] == 7
    assert product["purchase_price"] == Decimal("11.25")


def test_product_with_history_cannot_be_deleted(app_ctx):
    category_id = create_category()
    product_id = database.create_product(product_payload(category_id), initial_stock=1)
    with pytest.raises(database.BusinessRuleError, match="stock movement"):
        database.delete_product(product_id)
    assert database.get_product(product_id) is not None


def test_product_without_history_can_be_deleted(app_ctx):
    category_id = create_category()
    product_id = database.create_product(product_payload(category_id), initial_stock=0)
    database.delete_product(product_id)
    assert database.get_product(product_id) is None


# ---------------------------------------------------------------------------
# Stock In / Stock Out / Adjustment
# ---------------------------------------------------------------------------

def test_stock_in_increases_stock_and_records_movement(app_ctx):
    category_id = create_category()
    supplier_id = create_supplier()
    product_id = database.create_product(
        product_payload(category_id, supplier_id), initial_stock=10
    )

    result = database.record_stock_in(
        product_id,
        5,
        "2026-11-27",
        supplier_id=supplier_id,
        reference_number="GRN-1001",
        notes="Received delivery",
    )

    assert result["previous_stock"] == 10
    assert result["updated_stock"] == 15
    assert database.get_product(product_id)["current_stock"] == 15

    latest = movement_rows()[0]
    assert latest["movement_type"] == "IN"
    assert latest["quantity"] == 5
    assert latest["previous_stock"] == 10
    assert latest["updated_stock"] == 15
    assert latest["reference_number"] == "GRN-1001"


def test_stock_out_decreases_stock_and_rejects_insufficient(app_ctx):
    category_id = create_category()
    product_id = database.create_product(product_payload(category_id), initial_stock=10)

    result = database.record_stock_out(
        product_id, 4, "2026-11-27", reason="Sale", reference_number="SO-2001"
    )
    assert result["previous_stock"] == 10
    assert result["updated_stock"] == 6
    assert database.get_product(product_id)["current_stock"] == 6

    movement_count_before = len(movement_rows())
    with pytest.raises(database.InsufficientStockError):
        database.record_stock_out(product_id, 99, "2026-11-27", reason="Sale")

    assert database.get_product(product_id)["current_stock"] == 6
    assert len(movement_rows()) == movement_count_before


def test_stock_out_of_zero_is_rejected(app_ctx):
    category_id = create_category()
    product_id = database.create_product(product_payload(category_id), initial_stock=2)
    with pytest.raises(database.BusinessRuleError):
        database.record_stock_in(product_id, 0, "2026-11-27")
    with pytest.raises(database.BusinessRuleError):
        database.record_stock_out(product_id, 0, "2026-11-27", reason="Sale")
    assert database.get_product(product_id)["current_stock"] == 2


def test_adjustment_records_signed_difference_and_physical_count(app_ctx):
    category_id = create_category()
    product_id = database.create_product(product_payload(category_id), initial_stock=10)

    result = database.record_stock_adjustment(
        product_id,
        7,
        "2026-11-27",
        reason="Physical stock count",
        reference_number="ADJ-1",
    )

    assert result["physical_quantity"] == 7
    assert result["difference"] == -3
    assert result["previous_stock"] == 10
    assert result["updated_stock"] == 7
    assert database.get_product(product_id)["current_stock"] == 7

    latest = movement_rows()[0]
    assert latest["movement_type"] == "ADJUSTMENT"
    assert latest["quantity"] == -3          # signed difference
    assert latest["updated_stock"] == 7      # actual physical count
    assert latest["previous_stock"] == 10


def test_zero_difference_adjustment_is_rejected(app_ctx):
    category_id = create_category()
    product_id = database.create_product(product_payload(category_id), initial_stock=10)
    with pytest.raises(database.BusinessRuleError, match="matches system stock"):
        database.record_stock_adjustment(
            product_id, 10, "2026-11-27", reason="Count check"
        )
    assert database.get_product(product_id)["current_stock"] == 10


def test_stock_quantity_can_never_be_negative_at_database_level(app_ctx):
    category_id = create_category()
    product_id = database.create_product(product_payload(category_id), initial_stock=1)
    with pytest.raises(Exception):
        with database.transaction() as db:
            db.execute(
                "UPDATE products SET current_stock = -1 WHERE id = ?", (product_id,)
            )
    assert database.get_product(product_id)["current_stock"] == 1


# ---------------------------------------------------------------------------
# Atomicity and immutability
# ---------------------------------------------------------------------------

def test_duplicate_reference_rolls_back_product_update(app_ctx):
    category_id = create_category()
    product_id = database.create_product(product_payload(category_id), initial_stock=10)

    database.record_stock_in(
        product_id, 5, "2026-11-27", reference_number="GRN-ROLLBACK"
    )
    assert database.get_product(product_id)["current_stock"] == 15

    with pytest.raises(database.DuplicateReferenceError):
        database.record_stock_in(
            product_id, 7, "2026-11-27", reference_number="GRN-ROLLBACK"
        )

    # The balance update from the failed attempt must have been rolled back.
    assert database.get_product(product_id)["current_stock"] == 15
    assert len(movement_rows()) == 2


def test_transaction_helper_rolls_back_on_exception(app_ctx):
    category_id = create_category()
    product_id = database.create_product(product_payload(category_id), initial_stock=10)

    with pytest.raises(RuntimeError):
        with database.transaction() as db:
            db.execute(
                "UPDATE products SET current_stock = 999 WHERE id = ?", (product_id,)
            )
            raise RuntimeError("simulated failure")

    assert database.get_product(product_id)["current_stock"] == 10


def test_stock_movement_history_is_immutable(app_ctx):
    category_id = create_category()
    product_id = database.create_product(product_payload(category_id), initial_stock=10)
    movement_id = movement_rows()[0]["id"]

    with pytest.raises(Exception, match="immutable"):
        with database.transaction() as db:
            db.execute(
                "UPDATE stock_movements SET quantity = 999 WHERE id = ?",
                (movement_id,),
            )

    with pytest.raises(Exception, match="immutable"):
        with database.transaction() as db:
            db.execute("DELETE FROM stock_movements WHERE id = ?", (movement_id,))

    assert len(movement_rows()) == 1
    assert database.get_product(product_id)["current_stock"] == 10


# ---------------------------------------------------------------------------
# Deletion guards and Decimal valuation
# ---------------------------------------------------------------------------

def test_category_and_supplier_deletion_blocked_by_relationships(app_ctx):
    category_id = create_category()
    supplier_id = create_supplier()
    database.create_product(
        product_payload(category_id, supplier_id), initial_stock=1
    )

    with pytest.raises(database.BusinessRuleError, match="assigned"):
        database.delete_category(category_id)
    with pytest.raises(database.BusinessRuleError, match="referenced"):
        database.delete_supplier(supplier_id)


def test_dashboard_valuation_uses_decimal_cost_basis(app_ctx):
    category_id = create_category()
    for index, purchase_price in enumerate(
        (Decimal("0.10"), Decimal("0.20"), Decimal("0.30")), start=1
    ):
        database.create_product(
            product_payload(
                category_id,
                sku=f"DEC-{index}",
                product_name=f"Decimal Product {index}",
                purchase_price=purchase_price,
                selling_price=Decimal("1.00"),
            ),
            initial_stock=1,
        )

    stats = database.dashboard_stats()
    assert stats["inventory_value"] == Decimal("0.60")
    assert stats["retail_value"] == Decimal("3.00")
    assert quantize_money(stats["inventory_value"]) == Decimal("0.60")
    assert stats["total_products"] == 3
    assert stats["total_stock"] == 3
    assert stats["total_categories"] == 1


def test_low_and_out_of_stock_reports(app_ctx):
    category_id = create_category()
    in_stock_id = database.create_product(
        product_payload(category_id, sku="IN-1", minimum_stock=2), initial_stock=10
    )
    low_stock_id = database.create_product(
        product_payload(category_id, sku="LOW-1", minimum_stock=5), initial_stock=3
    )
    out_stock_id = database.create_product(
        product_payload(category_id, sku="OUT-1", minimum_stock=2), initial_stock=0
    )

    low_rows = database.report_low_stock_rows({})
    out_rows = database.report_out_of_stock_rows({})
    assert [row["id"] for row in low_rows] == [low_stock_id]
    assert [row["id"] for row in out_rows] == [out_stock_id]
    assert database.get_product(in_stock_id)["stock_status"] == "in"

    counts = database.stock_status_counts()
    assert counts == {"in": 1, "low": 1, "out": 1}


def test_category_wise_report_uses_decimal_totals(app_ctx):
    category_id = create_category()
    database.create_product(
        product_payload(
            category_id,
            sku="CAT-1",
            purchase_price=Decimal("100.10"),
            selling_price=Decimal("150.25"),
        ),
        initial_stock=3,
    )
    database.create_product(
        product_payload(
            category_id,
            sku="CAT-2",
            purchase_price=Decimal("0.20"),
            selling_price=Decimal("0.30"),
        ),
        initial_stock=1,
    )

    rows = database.report_category_rows({})
    assert len(rows) == 1
    assert rows[0]["product_count"] == 2
    assert rows[0]["unit_count"] == 4
    assert rows[0]["cost_value"] == Decimal("300.50")
    assert rows[0]["retail_value"] == Decimal("451.05")
