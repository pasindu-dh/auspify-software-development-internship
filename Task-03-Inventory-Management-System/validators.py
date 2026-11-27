"""Pure validation helpers for the Inventory Management System.

Nothing here imports Flask or SQLite.  The functions normalise form strings,
return field -> message validation maps, and convert values to typed payloads.
Database uniqueness and relationship checks live in ``database.py``.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from money import parse_money_input, quantize_money

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^\+?[0-9 ()\-.]{7,20}$")
ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SKU_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,49}$")

PRODUCT_FORM_FIELDS = (
    "product_name",
    "sku",
    "category_id",
    "supplier_id",
    "description",
    "purchase_price",
    "selling_price",
    "current_stock",
    "minimum_stock",
    "maximum_stock",
)
CATEGORY_FORM_FIELDS = ("category_name", "description")
SUPPLIER_FORM_FIELDS = ("supplier_name", "email", "phone", "address")
STOCK_IN_FORM_FIELDS = (
    "product_id",
    "quantity",
    "movement_date",
    "supplier_id",
    "reference_number",
    "notes",
)
STOCK_OUT_FORM_FIELDS = (
    "product_id",
    "quantity",
    "movement_date",
    "reason",
    "reference_number",
    "notes",
)
ADJUSTMENT_FORM_FIELDS = (
    "product_id",
    "physical_quantity",
    "movement_date",
    "reason",
    "reference_number",
    "notes",
)

PRODUCT_STATUSES = {"in", "low", "out"}
PRODUCT_SORT_KEYS = {
    "name",
    "sku",
    "code",
    "category",
    "supplier",
    "stock",
    "price",
    "cost",
    "created",
    "status",
}
MOVEMENT_TYPES = {"IN", "OUT", "ADJUSTMENT"}

MAX_STOCK = 1_000_000
MAX_MONEY = Decimal("999999999.99")
PER_PAGE_OPTIONS = (10, 15, 25, 50)


def collapse_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())


def normalise_sku(value: str) -> str:
    return (value or "").strip().upper()


def _optional(value: str | None) -> str | None:
    text = (value or "").strip()
    return text or None


def parse_iso_date(value: str | None) -> date | None:
    text = (value or "").strip()
    if not ISO_DATE_PATTERN.fullmatch(text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def normalise_date_filter(value: str | None) -> str | None:
    parsed = parse_iso_date(value)
    return parsed.isoformat() if parsed else None


def _parse_required_int(
    value: str,
    *,
    label: str,
    minimum: int,
    maximum: int | None = None,
) -> tuple[int | None, str | None]:
    text = (value or "").strip()
    if not text:
        return None, f"{label} is required."
    if not re.fullmatch(r"\d+", text):
        return None, f"{label} must be a whole number."
    number = int(text)
    if number < minimum:
        return None, f"{label} must be at least {minimum}."
    if maximum is not None and number > maximum:
        return None, f"{label} cannot exceed {maximum:,}."
    return number, None


def _parse_optional_int(
    value: str,
    *,
    label: str,
    minimum: int = 1,
    maximum: int | None = None,
) -> tuple[int | None, str | None]:
    text = (value or "").strip()
    if not text:
        return None, None
    if not re.fullmatch(r"\d+", text):
        return None, f"{label} must be a whole number."
    number = int(text)
    if number < minimum:
        return None, f"{label} must be at least {minimum}."
    if maximum is not None and number > maximum:
        return None, f"{label} cannot exceed {maximum:,}."
    return number, None


def _validate_money(
    value: str, label: str, errors: dict[str, str], field: str
) -> Decimal | None:
    parsed = parse_money_input(value)
    if parsed is None:
        errors[field] = f"Enter a valid {label.lower()}."
        return None
    if parsed < 0:
        errors[field] = f"{label} cannot be negative."
        return None
    if parsed > MAX_MONEY:
        errors[field] = f"{label} is too large."
        return None
    return quantize_money(parsed)


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------

def extract_product_form(form) -> dict[str, str]:
    data = {
        field: (form.get(field) or "").strip() for field in PRODUCT_FORM_FIELDS
    }
    data["product_name"] = collapse_whitespace(data["product_name"])
    data["sku"] = normalise_sku(data["sku"])
    data["description"] = data["description"].strip()
    return data


def validate_product(
    data: dict[str, str], *, is_edit: bool = False
) -> dict[str, str]:
    errors: dict[str, str] = {}

    product_name = data.get("product_name", "")
    if not product_name:
        errors["product_name"] = "Product name is required."
    elif len(product_name) < 2:
        errors["product_name"] = "Product name must be at least 2 characters."
    elif len(product_name) > 120:
        errors["product_name"] = "Product name must be 120 characters or fewer."

    sku = data.get("sku", "")
    if not sku:
        errors["sku"] = "SKU is required."
    elif not SKU_PATTERN.fullmatch(sku):
        errors["sku"] = (
            "SKU must be 2–50 characters using letters, numbers, dots, "
            "dashes or underscores."
        )

    category_id, error = _parse_required_int(
        data.get("category_id", ""), label="Category", minimum=1
    )
    if error:
        errors["category_id"] = error

    supplier_id, error = _parse_optional_int(
        data.get("supplier_id", ""), label="Supplier", minimum=1
    )
    if error:
        errors["supplier_id"] = error

    _validate_money(
        data.get("purchase_price", ""), "Purchase price", errors, "purchase_price"
    )
    _validate_money(
        data.get("selling_price", ""), "Selling price", errors, "selling_price"
    )

    if not is_edit:
        current_stock, error = _parse_required_int(
            data.get("current_stock", ""),
            label="Current stock",
            minimum=0,
            maximum=MAX_STOCK,
        )
        if error:
            errors["current_stock"] = error

    minimum_stock, error = _parse_required_int(
        data.get("minimum_stock", ""),
        label="Minimum stock level",
        minimum=0,
        maximum=MAX_STOCK,
    )
    if error:
        errors["minimum_stock"] = error

    maximum_stock, error = _parse_optional_int(
        data.get("maximum_stock", ""),
        label="Maximum stock level",
        minimum=0,
        maximum=MAX_STOCK,
    )
    if error:
        errors["maximum_stock"] = error

    if (
        minimum_stock is not None
        and maximum_stock is not None
        and maximum_stock < minimum_stock
    ):
        errors["maximum_stock"] = (
            "Maximum stock level cannot be lower than the minimum stock level."
        )

    description = data.get("description", "")
    if len(description) > 1000:
        errors["description"] = "Description must be 1,000 characters or fewer."

    return errors


def product_payload(data: dict[str, str], *, include_stock: bool = False) -> dict:
    payload = {
        "product_name": data["product_name"],
        "sku": normalise_sku(data["sku"]),
        "category_id": int(data["category_id"]),
        "supplier_id": int(data["supplier_id"]) if data.get("supplier_id") else None,
        "description": _optional(data.get("description", "")),
        "purchase_price": quantize_money(parse_money_input(data["purchase_price"])),
        "selling_price": quantize_money(parse_money_input(data["selling_price"])),
        "minimum_stock": int(data["minimum_stock"]),
        "maximum_stock": (
            int(data["maximum_stock"]) if data.get("maximum_stock") else None
        ),
    }
    if include_stock:
        payload["current_stock"] = int(data.get("current_stock") or 0)
    return payload


# ---------------------------------------------------------------------------
# Categories and suppliers
# ---------------------------------------------------------------------------

def extract_category_form(form) -> dict[str, str]:
    data = {
        field: (form.get(field) or "").strip() for field in CATEGORY_FORM_FIELDS
    }
    data["category_name"] = collapse_whitespace(data["category_name"])
    data["description"] = data["description"].strip()
    return data


def validate_category(data: dict[str, str]) -> dict[str, str]:
    errors: dict[str, str] = {}
    name = data.get("category_name", "")
    if not name:
        errors["category_name"] = "Category name is required."
    elif len(name) < 2:
        errors["category_name"] = "Category name must be at least 2 characters."
    elif len(name) > 60:
        errors["category_name"] = "Category name must be 60 characters or fewer."

    if len(data.get("description", "")) > 255:
        errors["description"] = "Description must be 255 characters or fewer."
    return errors


def category_payload(data: dict[str, str]) -> dict:
    return {
        "category_name": data["category_name"],
        "description": _optional(data.get("description", "")),
    }


def extract_supplier_form(form) -> dict[str, str]:
    data = {
        field: (form.get(field) or "").strip() for field in SUPPLIER_FORM_FIELDS
    }
    data["supplier_name"] = collapse_whitespace(data["supplier_name"])
    data["email"] = data["email"].strip().lower()
    data["phone"] = collapse_whitespace(data["phone"])
    data["address"] = collapse_whitespace(data["address"])
    return data


def validate_supplier(data: dict[str, str]) -> dict[str, str]:
    errors: dict[str, str] = {}

    name = data.get("supplier_name", "")
    if not name:
        errors["supplier_name"] = "Supplier name is required."
    elif len(name) < 2:
        errors["supplier_name"] = "Supplier name must be at least 2 characters."
    elif len(name) > 120:
        errors["supplier_name"] = "Supplier name must be 120 characters or fewer."

    email = data.get("email", "")
    if email:
        if len(email) > 120:
            errors["email"] = "Email address must be 120 characters or fewer."
        elif not EMAIL_PATTERN.fullmatch(email):
            errors["email"] = "Enter a valid email address."

    phone = data.get("phone", "")
    if phone:
        digits = re.sub(r"\D", "", phone)
        if not PHONE_PATTERN.fullmatch(phone) or not 7 <= len(digits) <= 15:
            errors["phone"] = "Enter a valid phone number (7–15 digits)."

    if len(data.get("address", "")) > 255:
        errors["address"] = "Address must be 255 characters or fewer."

    return errors


def supplier_payload(data: dict[str, str]) -> dict:
    return {
        "supplier_name": data["supplier_name"],
        "email": _optional(data.get("email", "")),
        "phone": _optional(data.get("phone", "")),
        "address": _optional(data.get("address", "")),
    }


# ---------------------------------------------------------------------------
# Stock forms
# ---------------------------------------------------------------------------

def extract_stock_form(form, fields) -> dict[str, str]:
    data = {field: (form.get(field) or "").strip() for field in fields}
    for field in ("reference_number", "reason", "notes"):
        if field in data:
            data[field] = data[field].strip()
    return data


def _validate_common_stock_fields(
    data: dict[str, str], errors: dict[str, str], today: date | None = None
) -> None:
    today = today or date.today()

    product_id = data.get("product_id", "")
    if not product_id:
        errors["product_id"] = "Select a product."
    elif not product_id.isdigit() or int(product_id) < 1:
        errors["product_id"] = "Select a valid product."

    movement_date = parse_iso_date(data.get("movement_date", ""))
    if movement_date is None:
        errors["movement_date"] = "Enter a valid transaction date."
    elif movement_date > today:
        errors["movement_date"] = "The transaction date cannot be in the future."

    reference = data.get("reference_number", "")
    if len(reference) > 50:
        errors["reference_number"] = "Reference number must be 50 characters or fewer."

    notes = data.get("notes", "")
    if len(notes) > 500:
        errors["notes"] = "Notes must be 500 characters or fewer."


def validate_stock_in(
    data: dict[str, str], today: date | None = None
) -> dict[str, str]:
    errors: dict[str, str] = {}
    _validate_common_stock_fields(data, errors, today)

    quantity, error = _parse_required_int(
        data.get("quantity", ""),
        label="Quantity received",
        minimum=1,
        maximum=MAX_STOCK,
    )
    if error:
        errors["quantity"] = error

    supplier_id, error = _parse_optional_int(
        data.get("supplier_id", ""), label="Supplier", minimum=1
    )
    if error:
        errors["supplier_id"] = error
    return errors


def validate_stock_out(
    data: dict[str, str], today: date | None = None
) -> dict[str, str]:
    errors: dict[str, str] = {}
    _validate_common_stock_fields(data, errors, today)

    quantity, error = _parse_required_int(
        data.get("quantity", ""),
        label="Quantity removed",
        minimum=1,
        maximum=MAX_STOCK,
    )
    if error:
        errors["quantity"] = error

    reason = data.get("reason", "")
    if not reason:
        errors["reason"] = "A reason is required."
    elif len(reason) > 120:
        errors["reason"] = "Reason must be 120 characters or fewer."
    return errors


def validate_adjustment(
    data: dict[str, str], today: date | None = None
) -> dict[str, str]:
    errors: dict[str, str] = {}
    _validate_common_stock_fields(data, errors, today)

    physical_quantity, error = _parse_required_int(
        data.get("physical_quantity", ""),
        label="Physical quantity",
        minimum=0,
        maximum=MAX_STOCK,
    )
    if error:
        errors["physical_quantity"] = error

    reason = data.get("reason", "")
    if not reason:
        errors["reason"] = "A reason is required."
    elif len(reason) > 120:
        errors["reason"] = "Reason must be 120 characters or fewer."
    return errors


def stock_in_payload(data: dict[str, str]) -> dict:
    return {
        "product_id": int(data["product_id"]),
        "quantity": int(data["quantity"]),
        "movement_date": data["movement_date"],
        "supplier_id": int(data["supplier_id"]) if data.get("supplier_id") else None,
        "reference_number": _optional(data.get("reference_number", "")),
        "notes": _optional(data.get("notes", "")),
    }


def stock_out_payload(data: dict[str, str]) -> dict:
    return {
        "product_id": int(data["product_id"]),
        "quantity": int(data["quantity"]),
        "movement_date": data["movement_date"],
        "reason": data["reason"],
        "reference_number": _optional(data.get("reference_number", "")),
        "notes": _optional(data.get("notes", "")),
    }


def adjustment_payload(data: dict[str, str]) -> dict:
    return {
        "product_id": int(data["product_id"]),
        "physical_quantity": int(data["physical_quantity"]),
        "movement_date": data["movement_date"],
        "reason": data["reason"],
        "reference_number": _optional(data.get("reference_number", "")),
        "notes": _optional(data.get("notes", "")),
    }


# ---------------------------------------------------------------------------
# Search / filter / report query strings
# ---------------------------------------------------------------------------

def _int_or_none(value: str | None) -> int | None:
    text = (value or "").strip()
    if not text.isdigit():
        return None
    number = int(text)
    return number if number > 0 else None


def _decimal_or_none(value: str | None) -> Decimal | None:
    parsed = parse_money_input(value)
    if parsed is None or parsed < 0:
        return None
    return quantize_money(parsed)


def _per_page(value: str | None, default: int) -> int:
    try:
        number = int(value or default)
    except (TypeError, ValueError):
        return default
    return number if number in PER_PAGE_OPTIONS else default


def _page(value: str | None) -> int:
    try:
        number = int(value or 1)
    except (TypeError, ValueError):
        return 1
    return max(1, number)


def parse_product_filters(args) -> tuple[dict, int, int]:
    status = (args.get("status") or "").strip().lower()
    sort_key = (args.get("sort") or "name").strip().lower()
    order = "desc" if (args.get("order") or "").strip().lower() == "desc" else "asc"

    filters = {
        "q": (args.get("q") or "").strip()[:100],
        "category_id": _int_or_none(args.get("category")),
        "status": status if status in PRODUCT_STATUSES else "",
        "price_min": _decimal_or_none(args.get("price_min")),
        "price_max": _decimal_or_none(args.get("price_max")),
        "stock_min": _int_or_none(args.get("stock_min")),
        "stock_max": _int_or_none(args.get("stock_max")),
        "sort": sort_key if sort_key in PRODUCT_SORT_KEYS else "name",
        "order": order,
    }
    return (
        filters,
        _page(args.get("page")),
        _per_page(args.get("per_page"), 15),
    )


def parse_movement_filters(args) -> tuple[dict, int, int]:
    movement_type = (args.get("type") or "").strip().upper()
    date_from = normalise_date_filter(args.get("date_from"))
    date_to = normalise_date_filter(args.get("date_to"))

    filters = {
        "q": (args.get("q") or "").strip()[:100],
        "product_id": _int_or_none(args.get("product_id")),
        "category_id": _int_or_none(args.get("category")),
        "movement_type": movement_type if movement_type in MOVEMENT_TYPES else "",
        "date_from": date_from,
        "date_to": date_to,
    }
    return (
        filters,
        _page(args.get("page")),
        _per_page(args.get("per_page"), 20),
    )


def parse_report_filters(args) -> tuple[dict, dict[str, str]]:
    errors: dict[str, str] = {}
    date_from_raw = (args.get("date_from") or "").strip()
    date_to_raw = (args.get("date_to") or "").strip()

    date_from = None
    date_to = None
    if date_from_raw:
        parsed = parse_iso_date(date_from_raw)
        if parsed is None:
            errors["date_from"] = "Enter a valid start date."
        else:
            date_from = parsed.isoformat()
    if date_to_raw:
        parsed = parse_iso_date(date_to_raw)
        if parsed is None:
            errors["date_to"] = "Enter a valid end date."
        else:
            date_to = parsed.isoformat()

    if date_from and date_to and date_from > date_to:
        errors["date_to"] = "The end date cannot be before the start date."

    filters = {
        "q": (args.get("q") or "").strip()[:100],
        "category_id": _int_or_none(args.get("category")),
        "date_from": date_from,
        "date_to": date_to,
    }
    return filters, errors


def report_date_error(filters: dict) -> str | None:
    if filters.get("date_from") and filters.get("date_to"):
        if filters["date_from"] > filters["date_to"]:
            return "The end date cannot be before the start date."
    return None


def report_period_label(filters: dict) -> str:
    start = filters.get("date_from")
    end = filters.get("date_to")
    if start and end:
        return f"{start} to {end}"
    if start:
        return f"From {start}"
    if end:
        return f"Up to {end}"
    return "All dates"
