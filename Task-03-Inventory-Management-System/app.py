"""Flask application for the Auspify Inventory Management System."""

from __future__ import annotations

import csv
import io
import math
import os
from datetime import date
from decimal import Decimal

from flask import (
    Flask,
    Response,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

import database
import validators
from money import (
    CURRENCY_SYMBOL,
    ZERO,
    format_money,
    format_money_input,
    quantize_money,
)


# ---------------------------------------------------------------------------
# Presentation helpers
# ---------------------------------------------------------------------------

STATUS_LABELS = {"in": "In Stock", "low": "Low Stock", "out": "Out of Stock"}
MOVEMENT_LABELS = {"IN": "Stock In", "OUT": "Stock Out", "ADJUSTMENT": "Adjustment"}


def movement_code(value) -> str:
    try:
        return f"MOV-{int(value):04d}"
    except (TypeError, ValueError):
        return "—"


def pretty_date(value) -> str:
    if not value:
        return "—"
    text = str(value)[:10]
    try:
        return date.fromisoformat(text).strftime("%d %b %Y")
    except ValueError:
        return str(value)


def lkr_filter(value) -> str:
    return format_money(value)


def money_input_filter(value) -> str:
    if value is None or value == "":
        return ""
    return format_money_input(value)


def quantity_filter(value) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "—"


def signed_quantity_filter(value) -> str:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return "—"
    return f"{number:+,}" if number else "0"


def status_label(value: str) -> str:
    return STATUS_LABELS.get(value, (value or "Unknown").replace("_", " ").title())


def status_class(value: str) -> str:
    return value if value in {"in", "low", "out"} else "neutral"


def movement_label(value: str) -> str:
    return MOVEMENT_LABELS.get(value, value or "—")


def movement_class(value: str) -> str:
    return (value or "").strip().lower() or "neutral"


def movement_quantity(movement: dict) -> str:
    quantity = int(movement.get("quantity") or 0)
    movement_type = movement.get("movement_type")
    if movement_type == "OUT":
        return f"-{quantity:,}"
    if movement_type == "ADJUSTMENT":
        return f"{quantity:+,}"
    return f"+{quantity:,}"


def movement_quantity_class(movement: dict) -> str:
    quantity = int(movement.get("quantity") or 0)
    movement_type = movement.get("movement_type")
    if movement_type == "OUT" or (movement_type == "ADJUSTMENT" and quantity < 0):
        return "negative"
    return "positive"


def stock_level_percent(product: dict) -> int:
    stock = int(product.get("current_stock") or 0)
    minimum = int(product.get("minimum_stock") or 0)
    maximum = product.get("maximum_stock")
    if maximum:
        ratio = (stock / maximum) * 100
    elif minimum > 0:
        ratio = (stock / minimum) * 100
    else:
        ratio = 100 if stock > 0 else 0
    return max(0, min(100, round(ratio)))


def csv_safe(value) -> str:
    """Neutralise spreadsheet formulas in exported text cells."""
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


def blank_product_form() -> dict[str, str]:
    return {
        "product_name": "",
        "sku": "",
        "category_id": "",
        "supplier_id": "",
        "description": "",
        "purchase_price": "",
        "selling_price": "",
        "current_stock": "0",
        "minimum_stock": "0",
        "maximum_stock": "",
    }


def product_form_values(product: dict) -> dict[str, str]:
    return {
        "product_name": product.get("product_name") or "",
        "sku": product.get("sku") or "",
        "category_id": str(product.get("category_id") or ""),
        "supplier_id": str(product.get("supplier_id") or ""),
        "description": product.get("description") or "",
        "purchase_price": format_money_input(product.get("purchase_price") or 0),
        "selling_price": format_money_input(product.get("selling_price") or 0),
        "current_stock": str(product.get("current_stock") or 0),
        "minimum_stock": str(product.get("minimum_stock") or 0),
        "maximum_stock": (
            str(product["maximum_stock"])
            if product.get("maximum_stock") is not None
            else ""
        ),
    }


def blank_category_form() -> dict[str, str]:
    return {"category_name": "", "description": ""}


def category_form_values(category: dict) -> dict[str, str]:
    return {
        "category_name": category.get("category_name") or "",
        "description": category.get("description") or "",
    }


def blank_supplier_form() -> dict[str, str]:
    return {"supplier_name": "", "email": "", "phone": "", "address": ""}


def supplier_form_values(supplier: dict) -> dict[str, str]:
    return {
        "supplier_name": supplier.get("supplier_name") or "",
        "email": supplier.get("email") or "",
        "phone": supplier.get("phone") or "",
        "address": supplier.get("address") or "",
    }


def blank_stock_in_form(product_id: str = "") -> dict[str, str]:
    return {
        "product_id": product_id,
        "quantity": "",
        "movement_date": date.today().isoformat(),
        "supplier_id": "",
        "reference_number": "",
        "notes": "",
    }


def blank_stock_out_form(product_id: str = "") -> dict[str, str]:
    return {
        "product_id": product_id,
        "quantity": "",
        "movement_date": date.today().isoformat(),
        "reason": "",
        "reference_number": "",
        "notes": "",
    }


def blank_adjustment_form(product_id: str = "") -> dict[str, str]:
    return {
        "product_id": product_id,
        "physical_quantity": "",
        "movement_date": date.today().isoformat(),
        "reason": "",
        "reference_number": "",
        "notes": "",
    }


def build_pagination(endpoint: str, page: int, per_page: int, total: int) -> dict:
    total_pages = max(1, math.ceil(total / per_page)) if per_page else 1
    page = min(max(1, page), total_pages)
    base_args = request.args.to_dict()
    base_args.pop("page", None)

    def page_url(number: int) -> str:
        return url_for(endpoint, page=number, **base_args)

    if total_pages <= 7:
        numbers = list(range(1, total_pages + 1))
    else:
        numbers = [1]
        start = max(2, page - 1)
        end = min(total_pages - 1, page + 1)
        if start > 2:
            numbers.append("…")
        numbers.extend(range(start, end + 1))
        if end < total_pages - 1:
            numbers.append("…")
        numbers.append(total_pages)

    page_links = []
    for item in numbers:
        if item == "…":
            page_links.append({"label": "…", "url": None, "active": False})
        else:
            page_links.append(
                {"label": item, "url": page_url(item), "active": item == page}
            )

    return {
        "page": page,
        "per_page": per_page,
        "total": total,
        "total_pages": total_pages,
        "has_previous": page > 1,
        "has_next": page < total_pages,
        "previous_url": page_url(page - 1) if page > 1 else None,
        "next_url": page_url(page + 1) if page < total_pages else None,
        "page_links": page_links,
        "start_index": (page - 1) * per_page + 1 if total else 0,
        "end_index": min(page * per_page, total),
    }


# ---------------------------------------------------------------------------
# Report catalogue
# ---------------------------------------------------------------------------

REPORT_TYPES = {
    "inventory": {
        "title": "Complete Inventory Report",
        "description": "Every product with stock levels, status and valuation.",
        "icon": "bi-box-seam",
        "kind": "products",
        "uses_dates": False,
        "columns": [
            {"key": "product_code", "label": "Product ID", "type": "text"},
            {"key": "product_name", "label": "Product", "type": "text"},
            {"key": "category_name", "label": "Category", "type": "text"},
            {"key": "supplier_name", "label": "Supplier", "type": "text"},
            {"key": "current_stock", "label": "Stock", "type": "int"},
            {"key": "minimum_stock", "label": "Min", "type": "int"},
            {"key": "stock_status", "label": "Status", "type": "status"},
            {"key": "purchase_price", "label": "Cost Price", "type": "money"},
            {"key": "selling_price", "label": "Selling Price", "type": "money"},
            {"key": "cost_value", "label": "Cost Value", "type": "money"},
        ],
    },
    "available": {
        "title": "Available Stock Report",
        "description": "Products that currently have stock on hand.",
        "icon": "bi-check2-square",
        "kind": "products",
        "uses_dates": False,
        "columns": [
            {"key": "product_code", "label": "Product ID", "type": "text"},
            {"key": "product_name", "label": "Product", "type": "text"},
            {"key": "category_name", "label": "Category", "type": "text"},
            {"key": "supplier_name", "label": "Supplier", "type": "text"},
            {"key": "current_stock", "label": "Stock", "type": "int"},
            {"key": "minimum_stock", "label": "Min", "type": "int"},
            {"key": "stock_status", "label": "Status", "type": "status"},
            {"key": "cost_value", "label": "Cost Value", "type": "money"},
        ],
    },
    "low": {
        "title": "Low Stock Report",
        "description": "Products at or below their minimum level, excluding zero stock.",
        "icon": "bi-exclamation-triangle",
        "kind": "products",
        "uses_dates": False,
        "columns": [
            {"key": "product_code", "label": "Product ID", "type": "text"},
            {"key": "product_name", "label": "Product", "type": "text"},
            {"key": "category_name", "label": "Category", "type": "text"},
            {"key": "supplier_name", "label": "Supplier", "type": "text"},
            {"key": "current_stock", "label": "Stock", "type": "int"},
            {"key": "minimum_stock", "label": "Min", "type": "int"},
            {"key": "stock_status", "label": "Status", "type": "status"},
            {"key": "cost_value", "label": "Cost Value", "type": "money"},
        ],
    },
    "out": {
        "title": "Out of Stock Report",
        "description": "Products with no units available.",
        "icon": "bi-x-octagon",
        "kind": "products",
        "uses_dates": False,
        "columns": [
            {"key": "product_code", "label": "Product ID", "type": "text"},
            {"key": "product_name", "label": "Product", "type": "text"},
            {"key": "category_name", "label": "Category", "type": "text"},
            {"key": "supplier_name", "label": "Supplier", "type": "text"},
            {"key": "minimum_stock", "label": "Min", "type": "int"},
            {"key": "stock_status", "label": "Status", "type": "status"},
        ],
    },
    "stock_in": {
        "title": "Stock In Report",
        "description": "Received stock movements within the selected period.",
        "icon": "bi-box-arrow-in-down",
        "kind": "movements",
        "uses_dates": True,
        "columns": [
            {"key": "id", "label": "Movement", "type": "movement_id"},
            {"key": "movement_date", "label": "Date", "type": "date"},
            {"key": "product_name", "label": "Product", "type": "text"},
            {"key": "category_name", "label": "Category", "type": "text"},
            {"key": "supplier_name", "label": "Supplier", "type": "text"},
            {"key": "quantity", "label": "Quantity", "type": "int"},
            {"key": "previous_stock", "label": "Previous", "type": "int"},
            {"key": "updated_stock", "label": "Updated", "type": "int"},
            {"key": "reference_number", "label": "Reference", "type": "text"},
        ],
    },
    "stock_out": {
        "title": "Stock Out Report",
        "description": "Removed stock movements within the selected period.",
        "icon": "bi-box-arrow-up",
        "kind": "movements",
        "uses_dates": True,
        "columns": [
            {"key": "id", "label": "Movement", "type": "movement_id"},
            {"key": "movement_date", "label": "Date", "type": "date"},
            {"key": "product_name", "label": "Product", "type": "text"},
            {"key": "category_name", "label": "Category", "type": "text"},
            {"key": "quantity", "label": "Quantity", "type": "int"},
            {"key": "previous_stock", "label": "Previous", "type": "int"},
            {"key": "updated_stock", "label": "Updated", "type": "int"},
            {"key": "reason", "label": "Reason", "type": "text"},
            {"key": "reference_number", "label": "Reference", "type": "text"},
        ],
    },
    "movements": {
        "title": "Stock Movement History",
        "description": "Every stock movement, including adjustments.",
        "icon": "bi-arrow-left-right",
        "kind": "movements",
        "uses_dates": True,
        "columns": [
            {"key": "id", "label": "Movement", "type": "movement_id"},
            {"key": "movement_date", "label": "Date", "type": "date"},
            {"key": "product_name", "label": "Product", "type": "text"},
            {"key": "movement_type", "label": "Type", "type": "movement_type"},
            {"key": "signed_change", "label": "Change", "type": "signed"},
            {"key": "previous_stock", "label": "Previous", "type": "int"},
            {"key": "updated_stock", "label": "Updated", "type": "int"},
            {"key": "reference_number", "label": "Reference", "type": "text"},
            {"key": "reason", "label": "Reason", "type": "text"},
        ],
    },
    "categories": {
        "title": "Category-wise Inventory Report",
        "description": "Stock and valuation grouped by category.",
        "icon": "bi-tags",
        "kind": "categories",
        "uses_dates": False,
        "columns": [
            {"key": "category_name", "label": "Category", "type": "text"},
            {"key": "product_count", "label": "Products", "type": "int"},
            {"key": "unit_count", "label": "Units", "type": "int"},
            {"key": "low_stock_count", "label": "Low", "type": "int"},
            {"key": "out_of_stock_count", "label": "Out", "type": "int"},
            {"key": "cost_value", "label": "Cost Value", "type": "money"},
            {"key": "retail_value", "label": "Retail Value", "type": "money"},
        ],
    },
    "valuation": {
        "title": "Inventory Valuation Report",
        "description": "Cost-basis valuation with selling value and potential margin.",
        "icon": "bi-cash-stack",
        "kind": "valuation",
        "uses_dates": False,
        "columns": [
            {"key": "product_code", "label": "Product ID", "type": "text"},
            {"key": "product_name", "label": "Product", "type": "text"},
            {"key": "category_name", "label": "Category", "type": "text"},
            {"key": "current_stock", "label": "Stock", "type": "int"},
            {"key": "purchase_price", "label": "Cost Price", "type": "money"},
            {"key": "cost_value", "label": "Cost Value", "type": "money"},
            {"key": "selling_price", "label": "Selling Price", "type": "money"},
            {"key": "retail_value", "label": "Retail Value", "type": "money"},
            {"key": "margin_value", "label": "Potential Margin", "type": "money"},
        ],
    },
}

PRODUCT_REPORT_KEYS = {"inventory", "available", "low", "out"}
MOVEMENT_REPORT_KEYS = {"stock_in", "stock_out", "movements"}


def _sum_money(rows: list[dict], key: str) -> Decimal:
    total = ZERO
    for row in rows:
        total += quantize_money(row.get(key) or ZERO)
    return quantize_money(total)


def _decorate_movement_report_rows(rows: list[dict]) -> list[dict]:
    for row in rows:
        quantity = int(row.get("quantity") or 0)
        if row.get("movement_type") == "OUT":
            row["signed_change"] = -quantity
        else:
            row["signed_change"] = quantity
    return rows


def build_summary(report_key: str, rows: list[dict]) -> list[dict]:
    if report_key in PRODUCT_REPORT_KEYS:
        return [
            {"label": "Products", "value": len(rows), "type": "int"},
            {
                "label": "Units in Stock",
                "value": sum(int(row.get("current_stock") or 0) for row in rows),
                "type": "int",
            },
            {
                "label": "Inventory Cost Value",
                "value": _sum_money(rows, "cost_value"),
                "type": "money",
            },
            {
                "label": "Retail Value",
                "value": _sum_money(rows, "retail_value"),
                "type": "money",
            },
        ]

    if report_key == "stock_in":
        return [
            {"label": "Stock In Records", "value": len(rows), "type": "int"},
            {
                "label": "Units Received",
                "value": sum(int(row.get("quantity") or 0) for row in rows),
                "type": "int",
            },
            {
                "label": "Products Affected",
                "value": len({row.get("product_id") for row in rows}),
                "type": "int",
            },
        ]

    if report_key == "stock_out":
        return [
            {"label": "Stock Out Records", "value": len(rows), "type": "int"},
            {
                "label": "Units Removed",
                "value": sum(int(row.get("quantity") or 0) for row in rows),
                "type": "int",
            },
            {
                "label": "Products Affected",
                "value": len({row.get("product_id") for row in rows}),
                "type": "int",
            },
        ]

    if report_key == "movements":
        return [
            {"label": "Movements", "value": len(rows), "type": "int"},
            {
                "label": "Units In",
                "value": sum(
                    int(row.get("quantity") or 0)
                    for row in rows
                    if row.get("movement_type") == "IN"
                ),
                "type": "int",
            },
            {
                "label": "Units Out",
                "value": sum(
                    int(row.get("quantity") or 0)
                    for row in rows
                    if row.get("movement_type") == "OUT"
                ),
                "type": "int",
            },
            {
                "label": "Net Change",
                "value": sum(int(row.get("signed_change") or 0) for row in rows),
                "type": "signed",
            },
        ]

    if report_key == "categories":
        return [
            {"label": "Categories", "value": len(rows), "type": "int"},
            {
                "label": "Products",
                "value": sum(int(row.get("product_count") or 0) for row in rows),
                "type": "int",
            },
            {
                "label": "Units",
                "value": sum(int(row.get("unit_count") or 0) for row in rows),
                "type": "int",
            },
            {
                "label": "Cost Value",
                "value": _sum_money(rows, "cost_value"),
                "type": "money",
            },
            {
                "label": "Retail Value",
                "value": _sum_money(rows, "retail_value"),
                "type": "money",
            },
        ]

    if report_key == "valuation":
        cost_value = _sum_money(rows, "cost_value")
        retail_value = _sum_money(rows, "retail_value")
        return [
            {"label": "Products", "value": len(rows), "type": "int"},
            {
                "label": "Units",
                "value": sum(int(row.get("current_stock") or 0) for row in rows),
                "type": "int",
            },
            {"label": "Cost Value", "value": cost_value, "type": "money"},
            {"label": "Retail Value", "value": retail_value, "type": "money"},
            {
                "label": "Potential Margin",
                "value": quantize_money(retail_value - cost_value),
                "type": "money",
            },
        ]

    return []


def build_report(report_key: str, filters: dict) -> dict:
    meta = REPORT_TYPES[report_key]

    if report_key == "inventory":
        rows = database.report_inventory_rows(filters)
    elif report_key == "available":
        rows = database.report_available_stock_rows(filters)
    elif report_key == "low":
        rows = database.report_low_stock_rows(filters)
    elif report_key == "out":
        rows = database.report_out_of_stock_rows(filters)
    elif report_key == "stock_in":
        rows = _decorate_movement_report_rows(
            database.report_movement_rows(filters, movement_type="IN")
        )
    elif report_key == "stock_out":
        rows = _decorate_movement_report_rows(
            database.report_movement_rows(filters, movement_type="OUT")
        )
    elif report_key == "movements":
        rows = _decorate_movement_report_rows(
            database.report_movement_rows(filters)
        )
    elif report_key == "categories":
        rows = database.report_category_rows(filters)
    elif report_key == "valuation":
        rows = database.report_valuation_rows(filters)
    else:
        raise KeyError(report_key)

    return {
        "key": report_key,
        **meta,
        "rows": rows,
        "summary": build_summary(report_key, rows),
    }


def csv_cell(value, value_type: str) -> str:
    if value is None or value == "":
        return ""
    if value_type == "money":
        return format_money(value, symbol=False)
    if value_type == "int":
        return str(int(value))
    if value_type == "signed":
        return str(int(value))
    if value_type == "date":
        return str(value)[:10]
    if value_type == "status":
        return status_label(str(value))
    if value_type == "movement_type":
        return movement_label(str(value))
    if value_type == "movement_id":
        return movement_code(value)
    return csv_safe(value)


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------

def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get(
            "SECRET_KEY", "dev-secret-key-change-before-deploying"
        ),
        DATABASE=os.path.join(app.instance_path, "inventory_management.db"),
    )
    if test_config:
        app.config.update(test_config)

    database.init_app(app)

    app.jinja_env.filters["lkr"] = lkr_filter
    app.jinja_env.filters["money_input"] = money_input_filter
    app.jinja_env.filters["qty"] = quantity_filter
    app.jinja_env.filters["signed_qty"] = signed_quantity_filter
    app.jinja_env.filters["pretty_date"] = pretty_date
    app.jinja_env.filters["status_label"] = status_label
    app.jinja_env.filters["status_class"] = status_class
    app.jinja_env.filters["movement_label"] = movement_label
    app.jinja_env.filters["movement_class"] = movement_class
    app.jinja_env.filters["movement_code"] = movement_code
    app.jinja_env.filters["movement_qty"] = movement_quantity
    app.jinja_env.filters["movement_qty_class"] = movement_quantity_class
    app.jinja_env.filters["stock_percent"] = stock_level_percent

    @app.context_processor
    def inject_layout_context() -> dict[str, object]:
        today = date.today()
        return {
            "current_date": today.strftime("%d %b %Y"),
            "current_year": today.year,
            "today_iso": today.isoformat(),
            "currency_symbol": CURRENCY_SYMBOL,
        }

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------

    @app.get("/")
    def dashboard():
        stats = database.dashboard_stats()
        status_counts = database.stock_status_counts()
        trend = database.movement_trend(days=7)
        recent = database.get_recent_movements(limit=8)
        low_stock = database.low_stock_products(limit=5)
        category_rows = database.report_category_rows({})
        category_rows.sort(key=lambda row: row["cost_value"], reverse=True)
        return render_template(
            "index.html",
            stats=stats,
            status_counts=status_counts,
            trend=trend,
            recent=recent,
            low_stock=low_stock,
            top_categories=category_rows[:4],
        )

    # ------------------------------------------------------------------
    # Products
    # ------------------------------------------------------------------

    @app.get("/products")
    def products():
        filters, page, per_page = validators.parse_product_filters(request.args)
        rows, total = database.list_products(filters, page=page, per_page=per_page)
        pagination = build_pagination("products", page, per_page, total)
        return render_template(
            "products.html",
            products=rows,
            filters=filters,
            categories=database.list_category_options(),
            pagination=pagination,
            total=total,
        )

    @app.route("/products/add", methods=["GET", "POST"])
    def add_product():
        categories = database.list_category_options()
        suppliers = database.list_supplier_options()

        if request.method == "POST":
            form_data = validators.extract_product_form(request.form)
            errors = validators.validate_product(form_data)

            if not errors:
                try:
                    payload = validators.product_payload(
                        form_data, include_stock=True
                    )
                    initial_stock = payload.pop("current_stock", 0)
                    product_id = database.create_product(payload, initial_stock)
                except database.DuplicateRecordError as exc:
                    errors[exc.field or "sku"] = str(exc)
                except database.BusinessRuleError as exc:
                    errors[exc.field or "_form"] = str(exc)
                else:
                    flash(
                        f"Product “{payload['product_name']}” was added successfully.",
                        "success",
                    )
                    return redirect(
                        url_for("product_detail", product_id=product_id)
                    )

            return (
                render_template(
                    "add_product.html",
                    data=form_data,
                    errors=errors,
                    categories=categories,
                    suppliers=suppliers,
                ),
                400,
            )

        return render_template(
            "add_product.html",
            data=blank_product_form(),
            errors={},
            categories=categories,
            suppliers=suppliers,
        )

    @app.get("/products/<int:product_id>")
    def product_detail(product_id: int):
        product = database.get_product(product_id)
        if product is None:
            abort(404)
        movements = database.get_product_movements(product_id, limit=10)
        return render_template(
            "product_detail.html", product=product, movements=movements
        )

    @app.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
    def edit_product(product_id: int):
        product = database.get_product(product_id)
        if product is None:
            abort(404)

        categories = database.list_category_options()
        suppliers = database.list_supplier_options()

        if request.method == "POST":
            form_data = validators.extract_product_form(request.form)
            errors = validators.validate_product(form_data, is_edit=True)

            if not errors:
                try:
                    database.update_product(
                        product_id,
                        validators.product_payload(form_data),
                    )
                except database.DuplicateRecordError as exc:
                    errors[exc.field or "sku"] = str(exc)
                except database.BusinessRuleError as exc:
                    errors[exc.field or "_form"] = str(exc)
                else:
                    flash(
                        f"Product “{form_data['product_name']}” was updated.",
                        "success",
                    )
                    return redirect(
                        url_for("product_detail", product_id=product_id)
                    )

            return (
                render_template(
                    "edit_product.html",
                    product=product,
                    data=form_data,
                    errors=errors,
                    categories=categories,
                    suppliers=suppliers,
                ),
                400,
            )

        return render_template(
            "edit_product.html",
            product=product,
            data=product_form_values(product),
            errors={},
            categories=categories,
            suppliers=suppliers,
        )

    @app.post("/products/<int:product_id>/delete")
    def delete_product(product_id: int):
        try:
            database.delete_product(product_id)
        except database.RecordNotFoundError:
            abort(404)
        except database.BusinessRuleError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("product_detail", product_id=product_id))

        flash("Product deleted successfully.", "success")
        return redirect(url_for("products"))

    # ------------------------------------------------------------------
    # Categories
    # ------------------------------------------------------------------

    @app.get("/categories")
    def categories():
        categories_list = database.list_categories()
        edit_id = request.args.get("edit")
        if edit_id:
            try:
                edit_id_int = int(edit_id)
            except ValueError:
                abort(404)
            category = database.get_category(edit_id_int)
            if category is None:
                abort(404)
            return render_template(
                "categories.html",
                categories=categories_list,
                data=category_form_values(category),
                errors={},
                form_mode="edit",
                edit_id=edit_id_int,
            )
        return render_template(
            "categories.html",
            categories=categories_list,
            data=blank_category_form(),
            errors={},
            form_mode="add",
            edit_id=None,
        )

    @app.post("/categories/add")
    def add_category():
        form_data = validators.extract_category_form(request.form)
        errors = validators.validate_category(form_data)
        if not errors:
            try:
                database.create_category(**validators.category_payload(form_data))
            except database.DuplicateRecordError as exc:
                errors[exc.field or "category_name"] = str(exc)
            else:
                flash("Category added successfully.", "success")
                return redirect(url_for("categories"))
        return (
            render_template(
                "categories.html",
                categories=database.list_categories(),
                data=form_data,
                errors=errors,
                form_mode="add",
                edit_id=None,
            ),
            400,
        )

    @app.post("/categories/<int:category_id>/edit")
    def edit_category(category_id: int):
        category = database.get_category(category_id)
        if category is None:
            abort(404)
        form_data = validators.extract_category_form(request.form)
        errors = validators.validate_category(form_data)
        if not errors:
            try:
                database.update_category(
                    category_id, **validators.category_payload(form_data)
                )
            except database.DuplicateRecordError as exc:
                errors[exc.field or "category_name"] = str(exc)
            else:
                flash("Category updated successfully.", "success")
                return redirect(url_for("categories"))
        return (
            render_template(
                "categories.html",
                categories=database.list_categories(),
                data=form_data,
                errors=errors,
                form_mode="edit",
                edit_id=category_id,
            ),
            400,
        )

    @app.post("/categories/<int:category_id>/delete")
    def delete_category(category_id: int):
        try:
            database.delete_category(category_id)
        except database.RecordNotFoundError:
            abort(404)
        except database.BusinessRuleError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("categories"))
        flash("Category deleted successfully.", "success")
        return redirect(url_for("categories"))

    # ------------------------------------------------------------------
    # Suppliers
    # ------------------------------------------------------------------

    @app.get("/suppliers")
    def suppliers():
        suppliers_list = database.list_suppliers()
        edit_id = request.args.get("edit")
        if edit_id:
            try:
                edit_id_int = int(edit_id)
            except ValueError:
                abort(404)
            supplier = database.get_supplier(edit_id_int)
            if supplier is None:
                abort(404)
            return render_template(
                "suppliers.html",
                suppliers=suppliers_list,
                data=supplier_form_values(supplier),
                errors={},
                form_mode="edit",
                edit_id=edit_id_int,
            )
        return render_template(
            "suppliers.html",
            suppliers=suppliers_list,
            data=blank_supplier_form(),
            errors={},
            form_mode="add",
            edit_id=None,
        )

    @app.post("/suppliers/add")
    def add_supplier():
        form_data = validators.extract_supplier_form(request.form)
        errors = validators.validate_supplier(form_data)
        if not errors:
            try:
                database.create_supplier(**validators.supplier_payload(form_data))
            except database.BusinessRuleError as exc:
                errors[exc.field or "_form"] = str(exc)
            else:
                flash("Supplier added successfully.", "success")
                return redirect(url_for("suppliers"))
        return (
            render_template(
                "suppliers.html",
                suppliers=database.list_suppliers(),
                data=form_data,
                errors=errors,
                form_mode="add",
                edit_id=None,
            ),
            400,
        )

    @app.post("/suppliers/<int:supplier_id>/edit")
    def edit_supplier(supplier_id: int):
        supplier = database.get_supplier(supplier_id)
        if supplier is None:
            abort(404)
        form_data = validators.extract_supplier_form(request.form)
        errors = validators.validate_supplier(form_data)
        if not errors:
            try:
                database.update_supplier(
                    supplier_id, **validators.supplier_payload(form_data)
                )
            except database.BusinessRuleError as exc:
                errors[exc.field or "_form"] = str(exc)
            else:
                flash("Supplier updated successfully.", "success")
                return redirect(url_for("suppliers"))
        return (
            render_template(
                "suppliers.html",
                suppliers=database.list_suppliers(),
                data=form_data,
                errors=errors,
                form_mode="edit",
                edit_id=supplier_id,
            ),
            400,
        )

    @app.post("/suppliers/<int:supplier_id>/delete")
    def delete_supplier(supplier_id: int):
        try:
            database.delete_supplier(supplier_id)
        except database.RecordNotFoundError:
            abort(404)
        except database.BusinessRuleError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("suppliers"))
        flash("Supplier deleted successfully.", "success")
        return redirect(url_for("suppliers"))

    # ------------------------------------------------------------------
    # Stock operations
    # ------------------------------------------------------------------

    @app.route("/stock-in", methods=["GET", "POST"])
    def stock_in():
        products = database.list_product_options()
        suppliers = database.list_supplier_options()
        recent = database.list_movements({"movement_type": "IN"}, 1, 6)[0]

        if request.method == "POST":
            data = validators.extract_stock_form(
                request.form, validators.STOCK_IN_FORM_FIELDS
            )
            errors = validators.validate_stock_in(data)
            if not errors:
                try:
                    result = database.record_stock_in(
                        **validators.stock_in_payload(data)
                    )
                except database.RecordNotFoundError as exc:
                    errors["product_id"] = str(exc)
                except database.DuplicateReferenceError as exc:
                    errors[exc.field or "reference_number"] = str(exc)
                except database.BusinessRuleError as exc:
                    errors[exc.field or "_form"] = str(exc)
                except database.ConflictError as exc:
                    errors["_form"] = str(exc)
                else:
                    flash(
                        f"Stock in recorded for {result['product_name']}: "
                        f"+{result['quantity']:,} unit(s), "
                        f"{result['previous_stock']:,} → {result['updated_stock']:,}.",
                        "success",
                    )
                    return redirect(url_for("stock_in"))
            return (
                render_template(
                    "stock_in.html",
                    products=products,
                    suppliers=suppliers,
                    data=data,
                    errors=errors,
                    recent=recent,
                ),
                400,
            )

        return render_template(
            "stock_in.html",
            products=products,
            suppliers=suppliers,
            data=blank_stock_in_form(request.args.get("product_id", "")),
            errors={},
            recent=recent,
        )

    @app.route("/stock-out", methods=["GET", "POST"])
    def stock_out():
        products = database.list_product_options()
        recent = database.list_movements({"movement_type": "OUT"}, 1, 6)[0]

        if request.method == "POST":
            data = validators.extract_stock_form(
                request.form, validators.STOCK_OUT_FORM_FIELDS
            )
            errors = validators.validate_stock_out(data)
            if not errors:
                try:
                    result = database.record_stock_out(
                        **validators.stock_out_payload(data)
                    )
                except database.RecordNotFoundError as exc:
                    errors["product_id"] = str(exc)
                except database.InsufficientStockError as exc:
                    errors["quantity"] = str(exc)
                except database.DuplicateReferenceError as exc:
                    errors[exc.field or "reference_number"] = str(exc)
                except database.BusinessRuleError as exc:
                    errors[exc.field or "_form"] = str(exc)
                except database.ConflictError as exc:
                    errors["_form"] = str(exc)
                else:
                    flash(
                        f"Stock out recorded for {result['product_name']}: "
                        f"-{result['quantity']:,} unit(s), "
                        f"{result['previous_stock']:,} → {result['updated_stock']:,}.",
                        "success",
                    )
                    return redirect(url_for("stock_out"))
            return (
                render_template(
                    "stock_out.html",
                    products=products,
                    data=data,
                    errors=errors,
                    recent=recent,
                ),
                400,
            )

        return render_template(
            "stock_out.html",
            products=products,
            data=blank_stock_out_form(request.args.get("product_id", "")),
            errors={},
            recent=recent,
        )

    @app.route("/stock-adjustment", methods=["GET", "POST"])
    def stock_adjustment():
        products = database.list_product_options()
        recent = database.list_movements(
            {"movement_type": "ADJUSTMENT"}, 1, 6
        )[0]

        if request.method == "POST":
            data = validators.extract_stock_form(
                request.form, validators.ADJUSTMENT_FORM_FIELDS
            )
            errors = validators.validate_adjustment(data)
            if not errors:
                try:
                    result = database.record_stock_adjustment(
                        **validators.adjustment_payload(data)
                    )
                except database.RecordNotFoundError as exc:
                    errors["product_id"] = str(exc)
                except database.DuplicateReferenceError as exc:
                    errors[exc.field or "reference_number"] = str(exc)
                except database.BusinessRuleError as exc:
                    errors[exc.field or "_form"] = str(exc)
                except database.ConflictError as exc:
                    errors["_form"] = str(exc)
                else:
                    flash(
                        f"Adjustment recorded for {result['product_name']}: "
                        f"physical count {result['physical_quantity']:,} "
                        f"(system {result['previous_stock']:,}, "
                        f"difference {result['difference']:+,}).",
                        "success",
                    )
                    return redirect(url_for("stock_adjustment"))
            return (
                render_template(
                    "stock_adjustment.html",
                    products=products,
                    data=data,
                    errors=errors,
                    recent=recent,
                ),
                400,
            )

        return render_template(
            "stock_adjustment.html",
            products=products,
            data=blank_adjustment_form(request.args.get("product_id", "")),
            errors={},
            recent=recent,
        )

    # ------------------------------------------------------------------
    # Movement history and low stock
    # ------------------------------------------------------------------

    @app.get("/stock-movements")
    def stock_movements():
        filters, page, per_page = validators.parse_movement_filters(request.args)
        movements, total = database.list_movements(
            filters, page=page, per_page=per_page
        )
        pagination = build_pagination("stock_movements", page, per_page, total)
        return render_template(
            "stock_movements.html",
            movements=movements,
            filters=filters,
            products=database.list_product_options(),
            categories=database.list_category_options(),
            pagination=pagination,
            total=total,
        )

    @app.get("/low-stock")
    def low_stock():
        filters, _page, _per_page = validators.parse_product_filters(request.args)
        status_filter = filters.get("status", "")
        query_filters = dict(filters)
        query_filters["status"] = ""

        if status_filter == "low":
            rows = database.report_low_stock_rows(query_filters)
        elif status_filter == "out":
            rows = database.report_out_of_stock_rows(query_filters)
        else:
            rows = database.report_product_rows(
                query_filters, status_mode="at_or_below_min"
            )

        rows.sort(
            key=lambda row: (
                int(row.get("current_stock") or 0),
                (row.get("product_name") or "").lower(),
            )
        )
        stats = database.dashboard_stats()
        units_to_reorder = sum(
            max(int(row["minimum_stock"]) - int(row["current_stock"]), 0)
            for row in rows
        )
        return render_template(
            "low_stock.html",
            products=rows,
            filters=filters,
            categories=database.list_category_options(),
            stats=stats,
            units_to_reorder=units_to_reorder,
            status_filter=status_filter,
        )

    # ------------------------------------------------------------------
    # Reports and CSV export
    # ------------------------------------------------------------------

    @app.get("/reports")
    def reports():
        report_key = request.args.get("report", "inventory")
        if report_key not in REPORT_TYPES:
            report_key = "inventory"

        filters, filter_errors = validators.parse_report_filters(request.args)
        report = build_report(report_key, filters)
        return (
            render_template(
                "reports.html",
                report=report,
                report_types=REPORT_TYPES,
                categories=database.list_category_options(),
                filters=filters,
                filter_errors=filter_errors,
            ),
            400 if filter_errors else 200,
        )

    @app.get("/reports/export")
    def export_report():
        report_key = request.args.get("report", "inventory")
        if report_key not in REPORT_TYPES:
            report_key = "inventory"

        filters, filter_errors = validators.parse_report_filters(request.args)
        if filter_errors:
            abort(400)

        report = build_report(report_key, filters)
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow([column["label"] for column in report["columns"]])
        for row in report["rows"]:
            writer.writerow(
                [
                    csv_cell(row.get(column["key"]), column["type"])
                    for column in report["columns"]
                ]
            )

        filename = f"{report_key}_report_{date.today():%Y%m%d}.csv"
        return Response(
            "﻿" + output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    # ------------------------------------------------------------------
    # Error handlers
    # ------------------------------------------------------------------

    @app.errorhandler(400)
    def bad_request(error):
        return (
            render_template(
                "error.html",
                code=400,
                title="Bad request",
                message="The request could not be processed. Please check the form and try again.",
            ),
            400,
        )

    @app.errorhandler(404)
    def not_found(error):
        return (
            render_template(
                "error.html",
                code=404,
                title="Page not found",
                message="We could not find the page or record you requested.",
            ),
            404,
        )

    @app.errorhandler(405)
    def method_not_allowed(error):
        return (
            render_template(
                "error.html",
                code=405,
                title="Method not allowed",
                message="This action does not accept that request method.",
            ),
            405,
        )

    @app.errorhandler(500)
    def server_error(error):
        app.logger.exception("Unhandled server error")
        return (
            render_template(
                "error.html",
                code=500,
                title="Something went wrong",
                message="An unexpected error occurred. Please try again.",
            ),
            500,
        )

    return app


if __name__ == "__main__":
    create_app().run(debug=True)
