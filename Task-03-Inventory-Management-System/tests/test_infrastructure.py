"""Infrastructure, dashboard, persistence and error-handling tests."""

from decimal import Decimal

import pytest

import database
from app import create_app


def test_empty_database_is_dynamic(client, page_text, app_ctx):
    stats = database.dashboard_stats()
    assert stats["total_products"] == 0
    assert stats["total_stock"] == 0
    assert stats["total_categories"] == 0
    assert stats["low_stock_count"] == 0
    assert stats["out_of_stock_count"] == 0
    assert stats["inventory_value"] == Decimal("0.00")

    response = client.get("/")
    assert response.status_code == 200
    text = page_text(response)
    assert "No products yet" in text
    assert "No stock movements yet" in text
    assert "Stock levels are healthy" in text


def test_dashboard_stats_are_calculated_from_database(
    client, make_product, page_text, app_ctx
):
    make_product(
        sku="DASH-IN",
        initial_stock=4,
        minimum_stock=2,
        purchase_price=Decimal("10.00"),
        selling_price=Decimal("15.00"),
    )
    make_product(
        sku="DASH-OUT",
        initial_stock=0,
        minimum_stock=1,
        purchase_price=Decimal("2.50"),
        selling_price=Decimal("4.00"),
    )
    make_product(
        sku="DASH-LOW",
        initial_stock=2,
        minimum_stock=5,
        purchase_price=Decimal("5.00"),
        selling_price=Decimal("8.00"),
    )

    stats = database.dashboard_stats()
    assert stats["total_products"] == 3
    assert stats["total_stock"] == 6
    assert stats["total_categories"] == 1
    assert stats["low_stock_count"] == 1
    assert stats["out_of_stock_count"] == 1
    assert stats["inventory_value"] == Decimal("50.00")
    assert stats["retail_value"] == Decimal("76.00")
    assert stats["potential_margin"] == Decimal("26.00")

    text = page_text(client.get("/"))
    assert "Rs. 50.00" in text
    assert "Rs. 76.00" in text


def test_database_persists_across_app_instances(tmp_path):
    database_path = str(tmp_path / "persistent.db")
    config = {
        "TESTING": True,
        "SECRET_KEY": "persistence-test",
        "DATABASE": database_path,
    }

    first_app = create_app(config)
    with first_app.app_context():
        category_id = database.create_category("Persistent Category")
        product_id = database.create_product(
            {
                "product_name": "Persistent Product",
                "sku": "PERSIST-1",
                "category_id": category_id,
                "supplier_id": None,
                "description": "Created in the first app instance",
                "purchase_price": Decimal("12.34"),
                "selling_price": Decimal("20.00"),
                "minimum_stock": 1,
                "maximum_stock": 10,
            },
            initial_stock=3,
        )

    second_app = create_app(config)
    with second_app.app_context():
        product = database.get_product(product_id)
        assert product is not None
        assert product["product_name"] == "Persistent Product"
        assert product["current_stock"] == 3
        assert len(database.get_product_movements(product_id)) == 1
        assert database.dashboard_stats()["total_products"] == 1


def test_schema_initialisation_is_idempotent(app_ctx, fetchone):
    database.init_db()
    database.init_db()
    assert fetchone("SELECT COUNT(*) AS count FROM products")["count"] == 0
    assert fetchone("SELECT COUNT(*) AS count FROM stock_movements")["count"] == 0


def test_invalid_request_methods_return_405(client, page_text):
    delete_via_get = client.get("/products/1/delete")
    assert delete_via_get.status_code == 405
    assert "Method not allowed" in page_text(delete_via_get)

    add_category_via_get = client.get("/categories/add")
    assert add_category_via_get.status_code == 405


def test_404_error_page_is_branded(client, page_text):
    response = client.get("/this-page-does-not-exist")
    assert response.status_code == 404
    text = page_text(response)
    assert "Page not found" in text
    assert "Back to dashboard" in text


def test_security_headers_are_present(client):
    response = client.get("/")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_500_handler_returns_error_page(tmp_path, monkeypatch, page_text):
    application = create_app(
        {
            "TESTING": False,
            "SECRET_KEY": "error-test",
            "DATABASE": str(tmp_path / "error.db"),
        }
    )

    def boom():
        raise RuntimeError("simulated internal failure")

    monkeypatch.setattr(database, "dashboard_stats", boom)
    client = application.test_client()
    response = client.get("/")
    assert response.status_code == 500
    text = page_text(response)
    assert "Something went wrong" in text
    assert "An unexpected error occurred" in text


def test_seed_demo_is_idempotent_and_reconciles(app_ctx, fetchone, fetchall):
    from seed_demo import seed_demo_data

    first = seed_demo_data()
    assert first["products_added"] == 30
    assert first["movements_added"] > 0

    products_after_first = fetchone(
        "SELECT COUNT(*) AS count FROM products"
    )["count"]
    movements_after_first = fetchone(
        "SELECT COUNT(*) AS count FROM stock_movements"
    )["count"]

    second = seed_demo_data()
    assert second["products_added"] == 0
    assert second["products_skipped"] == 30
    assert second["movements_added"] == 0
    assert (
        fetchone("SELECT COUNT(*) AS count FROM products")["count"]
        == products_after_first
    )
    assert (
        fetchone("SELECT COUNT(*) AS count FROM stock_movements")["count"]
        == movements_after_first
    )

    reconciliation = fetchall(
        """
        SELECT p.id, p.current_stock,
               COALESCE(SUM(
                   CASE
                       WHEN m.movement_type = 'IN' THEN m.quantity
                       WHEN m.movement_type = 'OUT' THEN -m.quantity
                       ELSE m.quantity
                   END
               ), 0) AS ledger_total
        FROM products p
        LEFT JOIN stock_movements m ON m.product_id = p.id
        GROUP BY p.id
        ORDER BY p.id
        """
    )
    assert len(reconciliation) == 30
    for row in reconciliation:
        assert row["current_stock"] == row["ledger_total"]


@pytest.mark.parametrize(
    "route,payload",
    [
        ("/products/add", {}),
        ("/categories/add", {}),
        ("/suppliers/add", {}),
        (
            "/stock-in",
            {
                "product_id": "9999",
                "quantity": "2",
                "movement_date": "2026-11-27",
            },
        ),
    ],
)
def test_invalid_forms_do_not_create_records(
    client, fetchone, route, payload
):
    response = client.post(route, data=payload)
    assert response.status_code == 400
    assert fetchone("SELECT COUNT(*) AS count FROM products")["count"] == 0
    assert fetchone("SELECT COUNT(*) AS count FROM categories")["count"] == 0
    assert fetchone("SELECT COUNT(*) AS count FROM suppliers")["count"] == 0
