"""Category and supplier management tests."""

import database


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------

def test_categories_page_loads(client, page_text):
    response = client.get("/categories")
    assert response.status_code == 200
    text = page_text(response)
    assert "Category management" in text
    assert "Add a category" in text
    assert "Category library" in text


def test_add_category(client, category_form, page_text, fetchone):
    response = client.post("/categories/add", data=category_form())
    assert response.status_code == 302

    category = fetchone(
        "SELECT * FROM categories WHERE category_name = ?", ("Electronics",)
    )
    assert category is not None
    assert category["description"] == "Computing and electronic equipment."

    listing = client.get("/categories")
    assert "Electronics" in page_text(listing)


def test_duplicate_category_is_case_insensitive(
    client, category_form, page_text, fetchone
):
    assert client.post("/categories/add", data=category_form()).status_code == 302
    duplicate = client.post(
        "/categories/add",
        data=category_form(category_name="electronics"),
    )
    assert duplicate.status_code == 400
    assert "already exists" in page_text(duplicate)
    assert fetchone("SELECT COUNT(*) AS count FROM categories")["count"] == 1


def test_edit_category(client, category_form, page_text, fetchone):
    client.post("/categories/add", data=category_form())
    category = fetchone(
        "SELECT id FROM categories WHERE category_name = ?", ("Electronics",)
    )

    form_page = client.get(f"/categories?edit={category['id']}")
    assert form_page.status_code == 200
    assert "Edit category" in page_text(form_page)
    assert 'value="Electronics"' in page_text(form_page)

    response = client.post(
        f"/categories/{category['id']}/edit",
        data=category_form(
            category_name="Office Essentials",
            description="Updated description",
        ),
    )
    assert response.status_code == 302
    updated = fetchone(
        "SELECT * FROM categories WHERE id = ?", (category["id"],)
    )
    assert updated["category_name"] == "Office Essentials"
    assert updated["description"] == "Updated description"


def test_edit_category_to_duplicate_name_is_rejected(
    client, category_form, page_text, fetchone
):
    client.post("/categories/add", data=category_form())
    client.post("/categories/add", data=category_form(category_name="Office"))
    office = fetchone(
        "SELECT id FROM categories WHERE category_name = ?", ("Office",)
    )
    response = client.post(
        f"/categories/{office['id']}/edit",
        data=category_form(category_name="ELECTRONICS"),
    )
    assert response.status_code == 400
    assert "already exists" in page_text(response)
    unchanged = fetchone("SELECT * FROM categories WHERE id = ?", (office["id"],))
    assert unchanged["category_name"] == "Office"


def test_delete_unused_category(client, category_form, fetchone):
    client.post("/categories/add", data=category_form())
    category = fetchone(
        "SELECT id FROM categories WHERE category_name = ?", ("Electronics",)
    )
    response = client.post(f"/categories/{category['id']}/delete")
    assert response.status_code == 302
    assert fetchone(
        "SELECT id FROM categories WHERE id = ?", (category["id"],)
    ) is None


def test_delete_category_assigned_to_products_is_blocked(
    client, category_id, make_product, page_text, fetchone
):
    make_product()
    response = client.post(
        f"/categories/{category_id}/delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert "assigned to 1 product" in page_text(response)
    assert fetchone(
        "SELECT id FROM categories WHERE id = ?", (category_id,)
    ) is not None


def test_category_validation_and_missing_ids(
    client, category_form, page_text, fetchone
):
    invalid = client.post(
        "/categories/add", data=category_form(category_name="")
    )
    assert invalid.status_code == 400
    assert "Category name is required." in page_text(invalid)
    assert fetchone("SELECT COUNT(*) AS count FROM categories")["count"] == 0

    assert client.get("/categories?edit=9999").status_code == 404
    assert (
        client.post("/categories/9999/edit", data=category_form()).status_code
        == 404
    )
    assert client.post("/categories/9999/delete").status_code == 404


# ---------------------------------------------------------------------------
# Suppliers
# ---------------------------------------------------------------------------

def test_suppliers_page_loads(client, page_text):
    response = client.get("/suppliers")
    assert response.status_code == 200
    text = page_text(response)
    assert "Supplier management" in text
    assert "Add a supplier" in text
    assert "Supplier directory" in text


def test_add_and_edit_supplier(client, supplier_form, page_text, fetchone):
    response = client.post("/suppliers/add", data=supplier_form())
    assert response.status_code == 302

    supplier = fetchone(
        "SELECT * FROM suppliers WHERE supplier_name = ?", ("Acme Supplies",)
    )
    assert supplier is not None
    assert supplier["email"] == "orders@acme.test"

    form_page = client.get(f"/suppliers?edit={supplier['id']}")
    assert form_page.status_code == 200
    assert "Edit supplier" in page_text(form_page)

    edit_response = client.post(
        f"/suppliers/{supplier['id']}/edit",
        data=supplier_form(
            supplier_name="Acme Supplies Ltd",
            email="hello@acme.test",
            phone="+94 77 123 4567",
        ),
    )
    assert edit_response.status_code == 302
    updated = fetchone(
        "SELECT * FROM suppliers WHERE id = ?", (supplier["id"],)
    )
    assert updated["supplier_name"] == "Acme Supplies Ltd"
    assert updated["email"] == "hello@acme.test"


def test_supplier_validation(client, supplier_form, page_text, fetchone):
    response = client.post(
        "/suppliers/add",
        data=supplier_form(
            supplier_name="",
            email="not-an-email",
            phone="abc",
        ),
    )
    assert response.status_code == 400
    text = page_text(response)
    assert "Supplier name is required." in text
    assert "Enter a valid email address." in text
    assert "Enter a valid phone number" in text
    assert fetchone("SELECT COUNT(*) AS count FROM suppliers")["count"] == 0


def test_delete_unused_supplier(client, supplier_form, fetchone):
    client.post("/suppliers/add", data=supplier_form())
    supplier = fetchone(
        "SELECT id FROM suppliers WHERE supplier_name = ?", ("Acme Supplies",)
    )
    response = client.post(f"/suppliers/{supplier['id']}/delete")
    assert response.status_code == 302
    assert fetchone(
        "SELECT id FROM suppliers WHERE id = ?", (supplier["id"],)
    ) is None


def test_delete_supplier_linked_to_product_is_blocked(
    client, supplier_id, make_product, page_text, fetchone
):
    make_product()
    response = client.post(
        f"/suppliers/{supplier_id}/delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert "cannot be deleted while linked" in page_text(response)
    assert fetchone(
        "SELECT id FROM suppliers WHERE id = ?", (supplier_id,)
    ) is not None


def test_delete_supplier_referenced_only_by_movements_is_blocked(
    client, app_ctx, make_product, page_text, fetchone
):
    supplier_a = database.create_supplier("Movement Supplier")
    supplier_b = database.create_supplier("Replacement Supplier")
    product_id = make_product(supplier_id=supplier_a, initial_stock=4)

    product = database.get_product(product_id)
    database.update_product(
        product_id,
        {
            "product_name": product["product_name"],
            "sku": product["sku"],
            "category_id": product["category_id"],
            "supplier_id": supplier_b,
            "description": product["description"],
            "purchase_price": product["purchase_price"],
            "selling_price": product["selling_price"],
            "minimum_stock": product["minimum_stock"],
            "maximum_stock": product["maximum_stock"],
        },
    )

    response = client.post(
        f"/suppliers/{supplier_a}/delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert "stock movement(s)" in page_text(response)
    assert fetchone(
        "SELECT id FROM suppliers WHERE id = ?", (supplier_a,)
    ) is not None


def test_supplier_missing_ids_return_404(client, supplier_form):
    assert client.get("/suppliers?edit=9999").status_code == 404
    assert (
        client.post("/suppliers/9999/edit", data=supplier_form()).status_code
        == 404
    )
    assert client.post("/suppliers/9999/delete").status_code == 404
