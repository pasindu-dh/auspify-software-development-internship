"""Search, filtering, report and CSV export tests."""

from __future__ import annotations

import csv
import io
from datetime import date, timedelta
from decimal import Decimal

import pytest

import database


@pytest.fixture()
def catalog(app_ctx, make_product):
    office_id = database.create_category("Office", "Office category")
    paper_id = database.create_supplier("PaperWorld", email="orders@paper.test")

    keyboard = make_product(
        product_name="Wireless Keyboard",
        sku="ELE-KB-100",
        initial_stock=10,
        minimum_stock=2,
        purchase_price=Decimal("10.00"),
        selling_price=Decimal("15.00"),
    )
    chair = make_product(
        product_name="Office Chair",
        sku="OFF-CH-200",
        initial_stock=2,
        minimum_stock=5,
        purchase_price=Decimal("100.00"),
        selling_price=Decimal("150.00"),
        category_id=office_id,
        supplier_id=paper_id,
    )
    cable = make_product(
        product_name="USB Cable",
        sku="ELE-CB-300",
        initial_stock=0,
        minimum_stock=1,
        purchase_price=Decimal("5.00"),
        selling_price=Decimal("8.00"),
    )
    return {
        "office_id": office_id,
        "paper_id": paper_id,
        "keyboard": keyboard,
        "chair": chair,
        "cable": cable,
    }


def parse_csv(response) -> list[list[str]]:
    text = response.data.decode("utf-8-sig")
    return list(csv.reader(io.StringIO(text)))


# ---------------------------------------------------------------------------
# Product search and filtering
# ---------------------------------------------------------------------------

def test_search_products_by_supported_fields(client, catalog, page_text):
    cases = {
        "keyboard": "Wireless Keyboard",
        "OFF-CH": "Office Chair",
        "PRD-0003": "USB Cable",
        "PaperWorld": "Office Chair",
    }
    for query, expected in cases.items():
        response = client.get(f"/products?q={query}")
        assert response.status_code == 200
        text = page_text(response)
        assert expected in text
        others = {
            "Wireless Keyboard",
            "Office Chair",
            "USB Cable",
        } - {expected}
        for other in others:
            assert other not in text


def test_filter_products_by_category(client, catalog, page_text):
    response = client.get(f"/products?category={catalog['office_id']}")
    assert response.status_code == 200
    text = page_text(response)
    assert "Office Chair" in text
    assert "Wireless Keyboard" not in text
    assert "USB Cable" not in text


def test_filter_products_by_stock_status(client, catalog, page_text):
    low = page_text(client.get("/products?status=low"))
    assert "Office Chair" in low
    assert "Wireless Keyboard" not in low
    assert "USB Cable" not in low

    out = page_text(client.get("/products?status=out"))
    assert "USB Cable" in out
    assert "Wireless Keyboard" not in out
    assert "Office Chair" not in out

    available = page_text(client.get("/products?status=in"))
    assert "Wireless Keyboard" in available
    assert "Office Chair" not in available
    assert "USB Cable" not in available


def test_filter_products_by_price_and_stock_range(client, catalog, page_text):
    price_text = page_text(
        client.get("/products?price_min=100&price_max=300")
    )
    assert "Office Chair" in price_text
    assert "Wireless Keyboard" not in price_text
    assert "USB Cable" not in price_text

    stock_text = page_text(
        client.get("/products?stock_min=1&stock_max=5")
    )
    assert "Office Chair" in stock_text
    assert "Wireless Keyboard" not in stock_text
    assert "USB Cable" not in stock_text


def test_search_and_filters_work_together(client, catalog, page_text):
    response = client.get(
        f"/products?q=office&status=low&category={catalog['office_id']}"
    )
    text = page_text(response)
    assert "Office Chair" in text
    assert "Wireless Keyboard" not in text
    assert "USB Cable" not in text

    no_match = client.get(
        f"/products?q=usb&category={catalog['office_id']}"
    )
    assert "No matching products" in page_text(no_match)


def test_product_sorting(client, catalog, page_text):
    descending = page_text(client.get("/products?sort=stock&order=desc"))
    assert descending.find("Wireless Keyboard") < descending.find("Office Chair") < descending.find("USB Cable")

    ascending = page_text(client.get("/products?sort=stock&order=asc"))
    assert ascending.find("USB Cable") < ascending.find("Office Chair") < ascending.find("Wireless Keyboard")


def test_low_stock_page_shows_only_products_below_minimum(
    client, catalog, page_text
):
    text = page_text(client.get("/low-stock"))
    assert "Office Chair" in text
    assert "USB Cable" in text
    assert "Wireless Keyboard" not in text
    assert "Units to Reorder" in text

    low_only = page_text(client.get("/low-stock?status=low"))
    assert "Office Chair" in low_only
    assert "USB Cable" not in low_only

    out_only = page_text(client.get("/low-stock?status=out"))
    assert "USB Cable" in out_only
    assert "Office Chair" not in out_only


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

def test_inventory_report_lists_every_product(client, catalog, page_text):
    response = client.get("/reports")
    assert response.status_code == 200
    text = page_text(response)
    assert "Complete Inventory Report" in text
    assert "Wireless Keyboard" in text
    assert "Office Chair" in text
    assert "USB Cable" in text
    assert "Rs. 300.00" in text  # cost value
    assert "Rs. 450.00" in text  # retail value


def test_available_low_and_out_reports(client, catalog, page_text):
    available = page_text(client.get("/reports?report=available"))
    assert "Wireless Keyboard" in available
    assert "Office Chair" in available
    assert "USB Cable" not in available

    low = page_text(client.get("/reports?report=low"))
    assert "Office Chair" in low
    assert "Wireless Keyboard" not in low
    assert "USB Cable" not in low

    out = page_text(client.get("/reports?report=out"))
    assert "USB Cable" in out
    assert "Wireless Keyboard" not in out
    assert "Office Chair" not in out


def test_stock_in_report_date_filter(
    client, catalog, stock_in, page_text
):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    stock_in(
        catalog["keyboard"],
        4,
        movement_date=yesterday,
        reference_number="GRN-REPORT-IN",
    )

    response = client.get(
        f"/reports?report=stock_in&date_from={yesterday}&date_to={yesterday}"
    )
    text = page_text(response)
    assert response.status_code == 200
    assert "GRN-REPORT-IN" in text
    assert "OPENING-" not in text


def test_stock_out_and_movement_reports(
    client, catalog, stock_out, adjust_stock, page_text
):
    stock_out(
        catalog["keyboard"],
        2,
        reason="Sale",
        reference_number="SO-REPORT-1",
    )
    adjust_stock(
        catalog["chair"],
        4,
        reason="Cycle count variance",
        reference_number="ADJ-REPORT-1",
    )

    out_report = page_text(client.get("/reports?report=stock_out"))
    assert "SO-REPORT-1" in out_report
    assert "Sale" in out_report

    movement_report = page_text(client.get("/reports?report=movements"))
    assert "SO-REPORT-1" in movement_report
    assert "ADJ-REPORT-1" in movement_report
    assert "Adjustment" in movement_report


def test_category_and_valuation_reports(client, catalog, page_text):
    category_report = client.get("/reports?report=categories")
    assert category_report.status_code == 200
    category_text = page_text(category_report)
    assert "Category-wise Inventory Report" in category_text
    assert "Electronics" in category_text
    assert "Office" in category_text
    assert "Cost Value" in category_text

    valuation = page_text(client.get("/reports?report=valuation"))
    assert "Inventory Valuation Report" in valuation
    assert "Rs. 300.00" in valuation
    assert "Rs. 450.00" in valuation
    assert "Potential Margin" in valuation
    assert "Rs. 150.00" in valuation


def test_report_filters_and_validation(client, catalog, page_text):
    category_filter = page_text(
        client.get(f"/reports?report=inventory&category={catalog['office_id']}")
    )
    assert "Office Chair" in category_filter
    assert "Wireless Keyboard" not in category_filter
    assert "USB Cable" not in category_filter

    search_filter = page_text(client.get("/reports?report=inventory&q=keyboard"))
    assert "Wireless Keyboard" in search_filter
    assert "Office Chair" not in search_filter
    assert "USB Cable" not in search_filter

    invalid_date = client.get("/reports?report=stock_in&date_from=bad-date")
    assert invalid_date.status_code == 400
    assert "Enter a valid start date." in page_text(invalid_date)

    reversed_range = client.get(
        "/reports?report=stock_in&date_from=2026-11-27&date_to=2026-11-01"
    )
    assert reversed_range.status_code == 400
    assert "end date cannot be before" in page_text(reversed_range)

    unknown_report = client.get("/reports?report=does-not-exist")
    assert unknown_report.status_code == 200
    assert "Complete Inventory Report" in page_text(unknown_report)


# ---------------------------------------------------------------------------
# CSV export
# ---------------------------------------------------------------------------

def test_csv_export_inventory(client, catalog):
    response = client.get("/reports/export?report=inventory")
    assert response.status_code == 200
    assert response.mimetype == "text/csv"
    assert "attachment" in response.headers["Content-Disposition"]
    assert "inventory_report_" in response.headers["Content-Disposition"]

    rows = parse_csv(response)
    assert rows[0][:3] == ["Product ID", "Product", "Category"]
    assert len(rows) == 4  # header + three products
    keyboard_row = next(row for row in rows if row[1] == "Wireless Keyboard")
    assert keyboard_row[0] == "PRD-0001"
    assert keyboard_row[-1] == "100.00"  # cost value, no currency symbol


def test_csv_export_respects_filters(client, catalog):
    response = client.get(
        f"/reports/export?report=inventory&category={catalog['office_id']}"
    )
    rows = parse_csv(response)
    assert len(rows) == 2
    assert rows[1][1] == "Office Chair"


def test_csv_export_neutralises_formula_cells(
    client, catalog, make_product
):
    make_product(
        product_name="=SUM(A1:A2)",
        sku="FORMULA-1",
        initial_stock=0,
    )
    response = client.get("/reports/export?report=inventory")
    rows = parse_csv(response)
    formula_row = next(row for row in rows if row[1] == "'=SUM(A1:A2)")
    assert formula_row[1].startswith("'=")


def test_csv_export_movement_and_valuation_reports(client, catalog):
    movement_response = client.get("/reports/export?report=movements")
    movement_rows = parse_csv(movement_response)
    assert movement_rows[0][0] == "Movement"
    assert any(row[0].startswith("MOV-") for row in movement_rows[1:])

    valuation_response = client.get("/reports/export?report=valuation")
    valuation_rows = parse_csv(valuation_response)
    assert "Cost Value" in valuation_rows[0]
    assert "Retail Value" in valuation_rows[0]

    invalid_export = client.get(
        "/reports/export?report=stock_in&date_from=not-a-date"
    )
    assert invalid_export.status_code == 400


def test_movement_pagination(client, make_product, page_text):
    for index in range(16):
        make_product(sku=f"HIST-PAGE-{index:03d}", initial_stock=1)

    first = client.get("/stock-movements?per_page=10")
    assert first.status_code == 200
    assert "Showing 1–10 of 16" in page_text(first)

    second = client.get("/stock-movements?per_page=10&page=2")
    assert "Showing 11–16 of 16" in page_text(second)
