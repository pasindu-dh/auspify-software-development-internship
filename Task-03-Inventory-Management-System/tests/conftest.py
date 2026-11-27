"""Shared pytest fixtures for the Inventory Management System.

Every test receives a brand-new SQLite file in pytest's temporary directory,
so the real instance database is never touched.
"""

from __future__ import annotations

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import database  # noqa: E402
from app import create_app  # noqa: E402

VALID_PRODUCT = {
    "product_name": "Test Keyboard",
    "sku": "TEST-KB-001",
    "description": "A test product",
    "purchase_price": "10.50",
    "selling_price": "15.00",
    "current_stock": "5",
    "minimum_stock": "2",
    "maximum_stock": "50",
}

VALID_CATEGORY = {
    "category_name": "Electronics",
    "description": "Computing and electronic equipment.",
}

VALID_SUPPLIER = {
    "supplier_name": "Acme Supplies",
    "email": "orders@acme.test",
    "phone": "+94 11 234 5678",
    "address": "12 Galle Road, Colombo",
}


@pytest.fixture()
def app(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret-key",
            "DATABASE": str(tmp_path / "test_inventory.db"),
        }
    )
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def app_ctx(app):
    with app.app_context():
        yield app


@pytest.fixture()
def db(app_ctx):
    """A direct connection for constraint and invariant checks."""
    return database.get_db()


@pytest.fixture()
def fetchone(app):
    def _fetchone(sql: str, parameters: tuple = ()):
        with app.app_context():
            row = database.get_db().execute(sql, parameters).fetchone()
            return dict(row) if row is not None else None

    return _fetchone


@pytest.fixture()
def fetchall(app):
    def _fetchall(sql: str, parameters: tuple = ()):
        with app.app_context():
            rows = database.get_db().execute(sql, parameters).fetchall()
            return [dict(row) for row in rows]

    return _fetchall


@pytest.fixture()
def page_text():
    def _page_text(response) -> str:
        return response.get_data(as_text=True)

    return _page_text


@pytest.fixture()
def category_id(app_ctx):
    return database.create_category("Electronics", "Test category")


@pytest.fixture()
def supplier_id(app_ctx):
    return database.create_supplier(
        "Acme Supplies",
        email="orders@acme.test",
        phone="+94 11 234 5678",
        address="12 Galle Road, Colombo",
    )


@pytest.fixture()
def make_product(app_ctx, category_id, supplier_id):
    counter = {"value": 0}

    def _make(
        *,
        sku: str | None = None,
        initial_stock: int = 5,
        **overrides,
    ) -> int:
        counter["value"] += 1
        data = {
            "product_name": f"Test Product {counter['value']}",
            "sku": sku or f"SKU-{counter['value']:03d}",
            "category_id": category_id,
            "supplier_id": supplier_id,
            "description": "Test product",
            "purchase_price": Decimal("10.50"),
            "selling_price": Decimal("15.00"),
            "minimum_stock": 2,
            "maximum_stock": 50,
        }
        data.update(overrides)
        return database.create_product(data, initial_stock=initial_stock)

    return _make


@pytest.fixture()
def product_form(category_id, supplier_id):
    def _form(**overrides) -> dict[str, str]:
        data = {
            **VALID_PRODUCT,
            "category_id": str(category_id),
            "supplier_id": str(supplier_id),
        }
        for key, value in overrides.items():
            data[key] = "" if value is None else str(value)
        return data

    return _form


@pytest.fixture()
def category_form():
    def _form(**overrides) -> dict[str, str]:
        return {**VALID_CATEGORY, **{k: str(v) for k, v in overrides.items()}}

    return _form


@pytest.fixture()
def supplier_form():
    def _form(**overrides) -> dict[str, str]:
        return {**VALID_SUPPLIER, **{k: str(v) for k, v in overrides.items()}}

    return _form


@pytest.fixture()
def stock_in(client):
    def _stock_in(
        product_id: int,
        quantity: int,
        *,
        movement_date: str | None = None,
        supplier_id: int | None = None,
        reference_number: str = "",
        notes: str = "",
    ):
        response = client.post(
            "/stock-in",
            data={
                "product_id": str(product_id),
                "quantity": str(quantity),
                "movement_date": movement_date or date.today().isoformat(),
                "supplier_id": str(supplier_id) if supplier_id else "",
                "reference_number": reference_number,
                "notes": notes,
            },
        )
        assert response.status_code == 302, response.get_data(as_text=True)
        return response

    return _stock_in


@pytest.fixture()
def stock_out(client):
    def _stock_out(
        product_id: int,
        quantity: int,
        *,
        movement_date: str | None = None,
        reason: str = "Sale",
        reference_number: str = "",
        notes: str = "",
    ):
        response = client.post(
            "/stock-out",
            data={
                "product_id": str(product_id),
                "quantity": str(quantity),
                "movement_date": movement_date or date.today().isoformat(),
                "reason": reason,
                "reference_number": reference_number,
                "notes": notes,
            },
        )
        assert response.status_code == 302, response.get_data(as_text=True)
        return response

    return _stock_out


@pytest.fixture()
def adjust_stock(client):
    def _adjust(
        product_id: int,
        physical_quantity: int,
        *,
        movement_date: str | None = None,
        reason: str = "Physical stock count",
        reference_number: str = "",
        notes: str = "",
    ):
        response = client.post(
            "/stock-adjustment",
            data={
                "product_id": str(product_id),
                "physical_quantity": str(physical_quantity),
                "movement_date": movement_date or date.today().isoformat(),
                "reason": reason,
                "reference_number": reference_number,
                "notes": notes,
            },
        )
        assert response.status_code == 302, response.get_data(as_text=True)
        return response

    return _adjust
