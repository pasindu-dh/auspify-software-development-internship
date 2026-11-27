"""Stock in, stock out, adjustment, history and atomicity tests."""

from datetime import date, timedelta

import pytest

import database


def movement_rows(fetchall, product_id):
    return fetchall(
        "SELECT * FROM stock_movements WHERE product_id = ? ORDER BY id",
        (product_id,),
    )


# ---------------------------------------------------------------------------
# Stock In
# ---------------------------------------------------------------------------

def test_stock_in_increases_stock_and_records_movement(
    client, make_product, supplier_id, page_text, fetchone, fetchall
):
    product_id = make_product(sku="IN-001", initial_stock=10)

    response = client.post(
        "/stock-in",
        data={
            "product_id": str(product_id),
            "quantity": "5",
            "movement_date": date.today().isoformat(),
            "supplier_id": str(supplier_id),
            "reference_number": "GRN-TEST-1",
            "notes": "Received delivery",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Stock in recorded" in page_text(response)

    product = fetchone("SELECT * FROM products WHERE id = ?", (product_id,))
    assert product["current_stock"] == 15

    movements = movement_rows(fetchall, product_id)
    assert len(movements) == 2
    latest = movements[-1]
    assert latest["movement_type"] == "IN"
    assert latest["quantity"] == 5
    assert latest["previous_stock"] == 10
    assert latest["updated_stock"] == 15
    assert latest["supplier_id"] == supplier_id
    assert latest["reference_number"] == "GRN-TEST-1"
    assert latest["notes"] == "Received delivery"


def test_stock_in_records_supplier_relationship(
    client, make_product, supplier_id, fetchall
):
    product_id = make_product(sku="IN-SUPPLIER", initial_stock=1)
    client.post(
        "/stock-in",
        data={
            "product_id": str(product_id),
            "quantity": "3",
            "movement_date": date.today().isoformat(),
            "supplier_id": str(supplier_id),
            "reference_number": "GRN-SUPPLIER",
            "notes": "",
        },
    )
    movements = movement_rows(fetchall, product_id)
    assert movements[-1]["supplier_id"] == supplier_id


# ---------------------------------------------------------------------------
# Stock Out
# ---------------------------------------------------------------------------

def test_stock_out_decreases_stock_and_records_movement(
    client, make_product, page_text, fetchone, fetchall
):
    product_id = make_product(sku="OUT-001", initial_stock=10)

    response = client.post(
        "/stock-out",
        data={
            "product_id": str(product_id),
            "quantity": "4",
            "movement_date": date.today().isoformat(),
            "reason": "Sale",
            "reference_number": "SO-TEST-1",
            "notes": "Customer order",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Stock out recorded" in page_text(response)

    assert fetchone(
        "SELECT current_stock FROM products WHERE id = ?", (product_id,)
    )["current_stock"] == 6

    movements = movement_rows(fetchall, product_id)
    latest = movements[-1]
    assert latest["movement_type"] == "OUT"
    assert latest["quantity"] == 4
    assert latest["previous_stock"] == 10
    assert latest["updated_stock"] == 6
    assert latest["reason"] == "Sale"
    assert latest["reference_number"] == "SO-TEST-1"


def test_stock_out_insufficient_stock_is_rejected(
    client, make_product, page_text, fetchone, fetchall
):
    product_id = make_product(sku="OUT-LOW", initial_stock=5)

    response = client.post(
        "/stock-out",
        data={
            "product_id": str(product_id),
            "quantity": "6",
            "movement_date": date.today().isoformat(),
            "reason": "Sale",
            "reference_number": "",
            "notes": "",
        },
    )
    assert response.status_code == 400
    assert "Insufficient stock" in page_text(response)
    assert "Only 5 unit(s) are available" in page_text(response)

    assert fetchone(
        "SELECT current_stock FROM products WHERE id = ?", (product_id,)
    )["current_stock"] == 5
    assert len(movement_rows(fetchall, product_id)) == 1


# ---------------------------------------------------------------------------
# Stock Adjustment
# ---------------------------------------------------------------------------

def test_adjustment_uses_physical_count_and_signed_difference(
    client, make_product, page_text, fetchone, fetchall
):
    product_id = make_product(sku="ADJ-001", initial_stock=10)

    response = client.post(
        "/stock-adjustment",
        data={
            "product_id": str(product_id),
            "physical_quantity": "7",
            "movement_date": date.today().isoformat(),
            "reason": "Annual physical stock count",
            "reference_number": "ADJ-TEST-1",
            "notes": "Count sheet 12",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    text = page_text(response)
    assert "physical count 7" in text
    assert "difference -3" in text

    assert fetchone(
        "SELECT current_stock FROM products WHERE id = ?", (product_id,)
    )["current_stock"] == 7

    latest = movement_rows(fetchall, product_id)[-1]
    assert latest["movement_type"] == "ADJUSTMENT"
    assert latest["quantity"] == -3       # signed difference
    assert latest["previous_stock"] == 10
    assert latest["updated_stock"] == 7   # physical count
    assert latest["reason"] == "Annual physical stock count"


def test_zero_difference_adjustment_is_rejected(
    client, make_product, page_text, fetchone, fetchall
):
    product_id = make_product(sku="ADJ-ZERO", initial_stock=10)
    response = client.post(
        "/stock-adjustment",
        data={
            "product_id": str(product_id),
            "physical_quantity": "10",
            "movement_date": date.today().isoformat(),
            "reason": "Count check",
            "reference_number": "",
            "notes": "",
        },
    )
    assert response.status_code == 400
    assert "matches system stock" in page_text(response)
    assert fetchone(
        "SELECT current_stock FROM products WHERE id = ?", (product_id,)
    )["current_stock"] == 10
    assert len(movement_rows(fetchall, product_id)) == 1


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def test_invalid_stock_forms_are_rejected(
    client, make_product, page_text, fetchone, fetchall
):
    product_id = make_product(sku="VALIDATE-1", initial_stock=5)
    future = (date.today() + timedelta(days=1)).isoformat()

    zero_quantity = client.post(
        "/stock-in",
        data={
            "product_id": str(product_id),
            "quantity": "0",
            "movement_date": date.today().isoformat(),
            "supplier_id": "",
            "reference_number": "",
            "notes": "",
        },
    )
    assert zero_quantity.status_code == 400
    assert "Quantity received must be at least 1." in page_text(zero_quantity)

    future_date = client.post(
        "/stock-in",
        data={
            "product_id": str(product_id),
            "quantity": "2",
            "movement_date": future,
            "supplier_id": "",
            "reference_number": "",
            "notes": "",
        },
    )
    assert future_date.status_code == 400
    assert "cannot be in the future" in page_text(future_date)

    missing_reason = client.post(
        "/stock-out",
        data={
            "product_id": str(product_id),
            "quantity": "1",
            "movement_date": date.today().isoformat(),
            "reason": "",
            "reference_number": "",
            "notes": "",
        },
    )
    assert missing_reason.status_code == 400
    assert "A reason is required." in page_text(missing_reason)

    negative_physical = client.post(
        "/stock-adjustment",
        data={
            "product_id": str(product_id),
            "physical_quantity": "-1",
            "movement_date": date.today().isoformat(),
            "reason": "Count correction",
            "reference_number": "",
            "notes": "",
        },
    )
    assert negative_physical.status_code == 400
    assert "Physical quantity must be a whole number." in page_text(
        negative_physical
    )

    assert fetchone(
        "SELECT current_stock FROM products WHERE id = ?", (product_id,)
    )["current_stock"] == 5
    assert len(movement_rows(fetchall, product_id)) == 1


def test_missing_product_is_rejected_for_stock_operations(
    client, page_text, fetchone, fetchall
):
    response = client.post(
        "/stock-in",
        data={
            "product_id": "9999",
            "quantity": "2",
            "movement_date": date.today().isoformat(),
            "supplier_id": "",
            "reference_number": "",
            "notes": "",
        },
    )
    assert response.status_code == 400
    assert "Product not found." in page_text(response)
    assert fetchone("SELECT COUNT(*) AS count FROM stock_movements")["count"] == 0


# ---------------------------------------------------------------------------
# Duplicate submissions and atomicity
# ---------------------------------------------------------------------------

def test_duplicate_reference_rolls_back_stock_update(
    client, make_product, page_text, fetchone, fetchall
):
    product_id = make_product(sku="DUP-REF", initial_stock=10)
    first = client.post(
        "/stock-in",
        data={
            "product_id": str(product_id),
            "quantity": "5",
            "movement_date": date.today().isoformat(),
            "supplier_id": "",
            "reference_number": "DUP-REF-1",
            "notes": "",
        },
    )
    assert first.status_code == 302
    assert fetchone(
        "SELECT current_stock FROM products WHERE id = ?", (product_id,)
    )["current_stock"] == 15

    duplicate = client.post(
        "/stock-in",
        data={
            "product_id": str(product_id),
            "quantity": "7",
            "movement_date": date.today().isoformat(),
            "supplier_id": "",
            "reference_number": "DUP-REF-1",
            "notes": "",
        },
    )
    assert duplicate.status_code == 400
    assert "already been recorded" in page_text(duplicate)

    # The failed update must have been rolled back with the duplicate insert.
    assert fetchone(
        "SELECT current_stock FROM products WHERE id = ?", (product_id,)
    )["current_stock"] == 15
    assert len(movement_rows(fetchall, product_id)) == 2


def test_transaction_rolls_back_when_movement_insert_fails(
    app_ctx, make_product, fetchone, fetchall, monkeypatch
):
    product_id = make_product(sku="ROLLBACK-1", initial_stock=10)

    def boom(*args, **kwargs):
        raise RuntimeError("simulated ledger failure")

    monkeypatch.setattr(database, "_insert_movement", boom)

    with pytest.raises(RuntimeError, match="simulated ledger failure"):
        database.record_stock_in(
            product_id,
            5,
            date.today().isoformat(),
            reference_number="ROLLBACK-REF",
        )

    assert fetchone(
        "SELECT current_stock FROM products WHERE id = ?", (product_id,)
    )["current_stock"] == 10
    assert len(movement_rows(fetchall, product_id)) == 1


# ---------------------------------------------------------------------------
# History, filtering, dynamic status and immutability
# ---------------------------------------------------------------------------

def test_movement_history_filters(
    client, make_product, stock_in, stock_out, page_text
):
    product_a = make_product(
        sku="HIST-A", product_name="History Product A", initial_stock=10
    )
    product_b = make_product(
        sku="HIST-B", product_name="History Product B", initial_stock=10
    )
    stock_in(product_a, 5, reference_number="HIST-IN-A")
    stock_out(product_b, 3, reason="Sale", reference_number="HIST-OUT-B")

    all_page = client.get("/stock-movements")
    assert all_page.status_code == 200
    all_text = page_text(all_page)
    assert "History Product A" in all_text
    assert "History Product B" in all_text

    type_page = client.get("/stock-movements?type=IN")
    type_text = page_text(type_page)
    assert "HIST-IN-A" in type_text
    assert "HIST-OUT-B" not in type_text

    product_page = client.get(f"/stock-movements?product_id={product_a}")
    product_text = page_text(product_page)
    assert "HIST-IN-A" in product_text
    assert "HIST-OUT-B" not in product_text

    date_page = client.get(
        f"/stock-movements?date_from={date.today().isoformat()}"
        f"&date_to={date.today().isoformat()}"
    )
    assert "History Product A" in page_text(date_page)


def test_stock_status_changes_dynamically(
    client, make_product, stock_in, stock_out, fetchone
):
    product_id = make_product(
        sku="STATUS-1", initial_stock=2, minimum_stock=5
    )
    assert database.get_product(product_id)["stock_status"] == "low"

    stock_in(product_id, 10, reference_number="STATUS-IN")
    assert database.get_product(product_id)["stock_status"] == "in"

    stock_out(product_id, 12, reason="Sale", reference_number="STATUS-OUT")
    assert database.get_product(product_id)["stock_status"] == "out"

    low_page = client.get("/low-stock")
    assert "Test Product 1" in low_page.get_data(as_text=True)


def test_movement_history_has_no_edit_or_delete_routes(
    client, make_product, fetchall
):
    product_id = make_product(sku="IMMUTABLE-1", initial_stock=5)
    movement = fetchall(
        "SELECT id FROM stock_movements WHERE product_id = ?", (product_id,)
    )[0]

    assert client.get(f"/stock-movements/{movement['id']}/edit").status_code == 404
    assert client.post(f"/stock-movements/{movement['id']}/delete").status_code == 404
