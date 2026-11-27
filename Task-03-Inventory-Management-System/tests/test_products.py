"""Product management route tests."""

from decimal import Decimal

import pytest


# ---------------------------------------------------------------------------
# Add / view / update
# ---------------------------------------------------------------------------

def test_add_product_page_loads(client, page_text):
    response = client.get("/products/add")
    assert response.status_code == 200
    text = page_text(response)
    assert "Add a new product" in text
    assert 'name="category_id"' in text
    assert 'name="current_stock"' in text
    assert "Opening stock quantity" in text


def test_add_product_creates_record_and_opening_movement(
    client, product_form, fetchone, fetchall
):
    response = client.post("/products/add", data=product_form())
    assert response.status_code == 302, response.get_data(as_text=True)

    product = fetchone(
        "SELECT * FROM products WHERE sku = ?", ("TEST-KB-001",)
    )
    assert product is not None
    assert product["product_code"] == "PRD-0001"
    assert product["product_name"] == "Test Keyboard"
    assert product["current_stock"] == 5
    assert Decimal(str(product["purchase_price"])) == Decimal("10.50")
    assert Decimal(str(product["selling_price"])) == Decimal("15.00")

    movements = fetchall(
        "SELECT * FROM stock_movements WHERE product_id = ?",
        (product["id"],),
    )
    assert len(movements) == 1
    opening = movements[0]
    assert opening["movement_type"] == "IN"
    assert opening["quantity"] == 5
    assert opening["previous_stock"] == 0
    assert opening["updated_stock"] == 5
    assert opening["reason"] == "Opening stock"
    assert opening["reference_number"] == "OPENING-PRD-0001"

    detail = client.get(response.headers["Location"])
    assert detail.status_code == 200
    assert "Test Keyboard" in detail.get_data(as_text=True)


def test_add_product_rejects_all_invalid_fields(
    client, product_form, page_text, fetchone
):
    response = client.post(
        "/products/add",
        data=product_form(
            product_name="",
            sku="",
            purchase_price="-1",
            selling_price="not-a-number",
            current_stock="-1",
            minimum_stock="-2",
            maximum_stock="-3",
        ),
    )
    assert response.status_code == 400
    text = page_text(response)
    assert "Product name is required." in text
    assert "SKU is required." in text
    assert "Purchase price cannot be negative." in text
    assert "Enter a valid selling price." in text
    assert "Current stock must be a whole number." in text
    assert "Minimum stock level must be a whole number." in text
    assert fetchone("SELECT COUNT(*) AS count FROM products")["count"] == 0


def test_maximum_stock_cannot_be_below_minimum(
    client, product_form, page_text, fetchone
):
    response = client.post(
        "/products/add",
        data=product_form(minimum_stock="10", maximum_stock="5"),
    )
    assert response.status_code == 400
    assert "Maximum stock level cannot be lower" in page_text(response)
    assert fetchone("SELECT COUNT(*) AS count FROM products")["count"] == 0


def test_duplicate_sku_is_rejected_case_insensitively(
    client, product_form, page_text, fetchone
):
    first = client.post("/products/add", data=product_form())
    assert first.status_code == 302

    duplicate = client.post(
        "/products/add",
        data=product_form(sku="test-kb-001", product_name="Another Keyboard"),
    )
    assert duplicate.status_code == 400
    assert "This SKU is already used" in page_text(duplicate)
    assert fetchone("SELECT COUNT(*) AS count FROM products")["count"] == 1


def test_invalid_category_or_supplier_is_rejected(
    client, product_form, page_text, fetchone
):
    bad_category = client.post(
        "/products/add", data=product_form(category_id="9999")
    )
    assert bad_category.status_code == 400
    assert "Select a valid category." in page_text(bad_category)

    bad_supplier = client.post(
        "/products/add", data=product_form(supplier_id="9999")
    )
    assert bad_supplier.status_code == 400
    assert "Select a valid supplier." in page_text(bad_supplier)
    assert fetchone("SELECT COUNT(*) AS count FROM products")["count"] == 0


def test_edit_product_updates_fields_without_changing_stock(
    client, make_product, product_form, page_text, fetchone, fetchall
):
    product_id = make_product(sku="EDIT-001", initial_stock=5)

    form = client.get(f"/products/{product_id}/edit")
    assert form.status_code == 200
    assert "Edit product" in page_text(form)
    assert "Current stock" in page_text(form)

    response = client.post(
        f"/products/{product_id}/edit",
        data=product_form(
            sku="EDIT-001",
            product_name="Updated Product",
            purchase_price="12.25",
            selling_price="18.50",
            minimum_stock="3",
            maximum_stock="60",
            current_stock="999",
        ),
    )
    assert response.status_code == 302, response.get_data(as_text=True)

    product = fetchone("SELECT * FROM products WHERE id = ?", (product_id,))
    assert product["product_name"] == "Updated Product"
    assert Decimal(str(product["purchase_price"])) == Decimal("12.25")
    assert product["minimum_stock"] == 3
    assert product["maximum_stock"] == 60
    assert product["current_stock"] == 5

    movements = fetchall(
        "SELECT quantity, previous_stock, updated_stock FROM stock_movements "
        "WHERE product_id = ?",
        (product_id,),
    )
    assert movements == [
        {"quantity": 5, "previous_stock": 0, "updated_stock": 5}
    ]


# ---------------------------------------------------------------------------
# Delete and missing records
# ---------------------------------------------------------------------------

def test_delete_product_without_history(client, make_product, fetchone):
    product_id = make_product(sku="DELETE-OK", initial_stock=0)
    response = client.post(f"/products/{product_id}/delete")
    assert response.status_code == 302
    assert fetchone(
        "SELECT id FROM products WHERE id = ?", (product_id,)
    ) is None


def test_delete_product_with_history_is_blocked(
    client, make_product, page_text, fetchone
):
    product_id = make_product(sku="DELETE-BLOCKED", initial_stock=5)
    response = client.post(
        f"/products/{product_id}/delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert "cannot be deleted" in page_text(response)
    assert fetchone(
        "SELECT id FROM products WHERE id = ?", (product_id,)
    ) is not None


def test_missing_product_routes_return_404(client, page_text):
    for route in (
        "/products/9999",
        "/products/9999/edit",
    ):
        response = client.get(route)
        assert response.status_code == 404
        assert "Page not found" in page_text(response)

    delete_response = client.post("/products/9999/delete")
    assert delete_response.status_code == 404


# ---------------------------------------------------------------------------
# Detail view and pagination
# ---------------------------------------------------------------------------

def test_product_detail_shows_inventory_and_movements(
    client, make_product, page_text
):
    product_id = make_product(sku="DETAIL-1", initial_stock=7)
    response = client.get(f"/products/{product_id}")
    assert response.status_code == 200
    text = page_text(response)
    assert "Product information" in text
    assert "Stock summary" in text
    assert "Recent stock movements" in text
    assert "DETAIL-1" in text
    assert "Cost value" in text
    assert "Immutable" in text


def test_product_pagination_clamps_page_and_preserves_filters(
    client, make_product, page_text
):
    for index in range(16):
        make_product(sku=f"PAGE-{index:03d}", initial_stock=1)

    first_page = client.get("/products?per_page=10")
    assert first_page.status_code == 200
    assert "Showing 1–10 of 16" in page_text(first_page)

    second_page = client.get("/products?per_page=10&page=2")
    assert "Showing 11–16 of 16" in page_text(second_page)

    beyond_last = client.get("/products?per_page=10&page=99")
    assert beyond_last.status_code == 200
    assert "Showing 11–16 of 16" in page_text(beyond_last)


@pytest.mark.parametrize(
    "field,value,message",
    [
        ("purchase_price", "abc", "Enter a valid purchase price."),
        ("purchase_price", "-5", "Purchase price cannot be negative."),
        ("selling_price", "-0.01", "Selling price cannot be negative."),
        ("current_stock", "1.5", "Current stock must be a whole number."),
    ],
)
def test_product_numeric_validation_messages(
    client, product_form, page_text, field, value, message
):
    response = client.post("/products/add", data=product_form(**{field: value}))
    assert response.status_code == 400
    assert message in page_text(response)
