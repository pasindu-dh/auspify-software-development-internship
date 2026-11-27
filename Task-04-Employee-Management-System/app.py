"""Flask application for the Auspify Employee Management System."""

from __future__ import annotations

import csv
import hmac
import io
import math
import os
import secrets
from datetime import date, timedelta

from flask import (
    Flask,
    Response,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

import database
import validators

CSRF_SESSION_KEY = "_csrf_token"
CSRF_FIELD = "csrf_token"


# ---------------------------------------------------------------------------
# Presentation helpers
# ---------------------------------------------------------------------------

def pretty_date(value) -> str:
    if not value:
        return "—"
    text = str(value)[:10]
    try:
        return date.fromisoformat(text).strftime("%d %b %Y")
    except ValueError:
        return str(value)


def initials(value) -> str:
    parts = (value or "").split()
    if not parts:
        return "?"
    return "".join(part[0] for part in parts[:2]).upper()


def status_class(value: str) -> str:
    normalised = (value or "").strip().lower().replace(" ", "-")
    return normalised if normalised in {"active", "inactive", "on-leave"} else "neutral"


def type_class(value: str) -> str:
    normalised = (value or "").strip().lower().replace(" ", "-")
    return normalised if normalised in {"full-time", "part-time", "contract"} else "neutral"


def qty(value) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "—"


def csv_safe(value) -> str:
    """Neutralise spreadsheet formulas in exported text cells."""
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


def csv_cell(value, value_type: str) -> str:
    if value is None or value == "":
        return ""
    if value_type == "date":
        return str(value)[:10]
    if value_type == "int":
        return str(int(value))
    if value_type in {"status", "type"}:
        return csv_safe(str(value))
    if value_type == "code":
        return csv_safe(str(value))
    return csv_safe(value)


def blank_employee_form() -> dict[str, str]:
    return {
        "first_name": "",
        "last_name": "",
        "email": "",
        "phone": "",
        "gender": "",
        "date_of_birth": "",
        "address": "",
        "department_id": "",
        "job_title": "",
        "employment_type": "",
        "hire_date": "",
        "employment_status": "Active",
        "emergency_contact": "",
        "emergency_phone": "",
        "notes": "",
    }


def employee_form_values(employee: dict) -> dict[str, str]:
    return {
        "first_name": employee.get("first_name") or "",
        "last_name": employee.get("last_name") or "",
        "email": employee.get("email") or "",
        "phone": employee.get("phone") or "",
        "gender": employee.get("gender") or "",
        "date_of_birth": employee.get("date_of_birth") or "",
        "address": employee.get("address") or "",
        "department_id": str(employee.get("department_id") or ""),
        "job_title": employee.get("job_title") or "",
        "employment_type": employee.get("employment_type") or "",
        "hire_date": employee.get("hire_date") or "",
        "employment_status": employee.get("employment_status") or "",
        "emergency_contact": employee.get("emergency_contact") or "",
        "emergency_phone": employee.get("emergency_phone") or "",
        "notes": employee.get("notes") or "",
    }


def blank_department_form() -> dict[str, str]:
    return {"department_code": "", "department_name": "", "description": ""}


def department_form_values(department: dict) -> dict[str, str]:
    return {
        "department_code": department.get("department_code") or "",
        "department_name": department.get("department_name") or "",
        "description": department.get("description") or "",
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

EMPLOYEE_REPORT_COLUMNS = [
    {"key": "employee_code", "label": "Employee ID", "type": "code"},
    {"key": "full_name", "label": "Employee", "type": "text"},
    {"key": "department_name", "label": "Department", "type": "text"},
    {"key": "job_title", "label": "Job Title", "type": "text"},
    {"key": "employment_type", "label": "Type", "type": "type"},
    {"key": "employment_status", "label": "Status", "type": "status"},
    {"key": "hire_date", "label": "Hire Date", "type": "date"},
    {"key": "email", "label": "Email", "type": "text"},
    {"key": "phone", "label": "Phone", "type": "text"},
]

REPORT_TYPES = {
    "complete": {
        "title": "Complete Employee Report",
        "short": "All employees",
        "description": "Every employee record with department, role, status and contact details.",
        "icon": "bi-people-fill",
        "row_kind": "employee",
        "status_filter": True,
        "forced_status": None,
        "uses_dates": True,
        "columns": EMPLOYEE_REPORT_COLUMNS,
    },
    "active": {
        "title": "Active Employees Report",
        "short": "Active",
        "description": "Employees who are currently Active and available for work.",
        "icon": "bi-person-check-fill",
        "row_kind": "employee",
        "status_filter": False,
        "forced_status": "Active",
        "uses_dates": True,
        "columns": EMPLOYEE_REPORT_COLUMNS,
    },
    "inactive": {
        "title": "Inactive Employees Report",
        "short": "Inactive",
        "description": "Employees whose records are marked Inactive.",
        "icon": "bi-person-dash-fill",
        "row_kind": "employee",
        "status_filter": False,
        "forced_status": "Inactive",
        "uses_dates": True,
        "columns": EMPLOYEE_REPORT_COLUMNS,
    },
    "on_leave": {
        "title": "Employees On Leave Report",
        "short": "On leave",
        "description": "Employees who are currently On Leave.",
        "icon": "bi-person-workspace",
        "row_kind": "employee",
        "status_filter": False,
        "forced_status": "On Leave",
        "uses_dates": True,
        "columns": EMPLOYEE_REPORT_COLUMNS,
    },
    "department": {
        "title": "Department-wise Employee Report",
        "short": "By department",
        "description": "Employee totals and status breakdown grouped by department.",
        "icon": "bi-diagram-3-fill",
        "row_kind": "department",
        "status_filter": True,
        "forced_status": None,
        "uses_dates": True,
        "columns": [
            {"key": "department_code", "label": "Code", "type": "text"},
            {"key": "department_name", "label": "Department", "type": "text"},
            {"key": "employee_count", "label": "Employees", "type": "int"},
            {"key": "active_count", "label": "Active", "type": "int"},
            {"key": "inactive_count", "label": "Inactive", "type": "int"},
            {"key": "on_leave_count", "label": "On Leave", "type": "int"},
        ],
    },
    "employment_type": {
        "title": "Employment Type Report",
        "short": "By type",
        "description": "Employee totals and status breakdown by employment type.",
        "icon": "bi-briefcase-fill",
        "row_kind": "type",
        "status_filter": True,
        "forced_status": None,
        "uses_dates": True,
        "columns": [
            {"key": "employment_type", "label": "Employment Type", "type": "type"},
            {"key": "employee_count", "label": "Employees", "type": "int"},
            {"key": "active_count", "label": "Active", "type": "int"},
            {"key": "inactive_count", "label": "Inactive", "type": "int"},
            {"key": "on_leave_count", "label": "On Leave", "type": "int"},
        ],
    },
    "recently_joined": {
        "title": "Recently Joined Employees Report",
        "short": "Recent hires",
        "description": "Employees hired within the last 30 days, newest first.",
        "icon": "bi-person-plus-fill",
        "row_kind": "recent",
        "status_filter": True,
        "forced_status": None,
        "uses_dates": True,
        "columns": EMPLOYEE_REPORT_COLUMNS,
    },
}


def build_summary(report: dict, rows: list[dict]) -> list[dict]:
    """Summary tiles derived from the exact rows shown/exported."""
    kind = report["row_kind"]

    if kind in {"employee", "recent"}:
        total = len(rows)
        active = sum(1 for row in rows if row.get("employment_status") == "Active")
        inactive = sum(
            1 for row in rows if row.get("employment_status") == "Inactive"
        )
        on_leave = sum(
            1 for row in rows if row.get("employment_status") == "On Leave"
        )
        departments = len({row.get("department_id") for row in rows})
        first_label = "New Hires" if report["key"] == "recently_joined" else "Employees"
        last_label = "Departments"
        last_value = departments
    elif kind == "department":
        total = sum(int(row.get("employee_count") or 0) for row in rows)
        active = sum(int(row.get("active_count") or 0) for row in rows)
        inactive = sum(int(row.get("inactive_count") or 0) for row in rows)
        on_leave = sum(int(row.get("on_leave_count") or 0) for row in rows)
        first_label = "Employees"
        last_label = "Departments"
        last_value = sum(
            1 for row in rows if int(row.get("employee_count") or 0) > 0
        )
    else:
        total = sum(int(row.get("employee_count") or 0) for row in rows)
        active = sum(int(row.get("active_count") or 0) for row in rows)
        inactive = sum(int(row.get("inactive_count") or 0) for row in rows)
        on_leave = sum(int(row.get("on_leave_count") or 0) for row in rows)
        first_label = "Employees"
        last_label = "Types"
        last_value = sum(
            1 for row in rows if int(row.get("employee_count") or 0) > 0
        )

    return [
        {"label": first_label, "value": total, "type": "int"},
        {"label": "Active", "value": active, "type": "int"},
        {"label": "Inactive", "value": inactive, "type": "int"},
        {"label": "On Leave", "value": on_leave, "type": "int"},
        {"label": last_label, "value": last_value, "type": "int"},
    ]


def build_report(report_key: str, filters: dict) -> dict:
    if report_key not in REPORT_TYPES:
        report_key = "complete"
    report = REPORT_TYPES[report_key]
    kind = report["row_kind"]

    if kind == "employee":
        rows = database.report_employee_rows(
            filters, forced_status=report["forced_status"]
        )
    elif kind == "recent":
        rows = database.report_recently_joined_rows(filters)
    elif kind == "department":
        rows = database.report_department_rows(filters)
    elif kind == "type":
        rows = database.report_employment_type_rows(filters)
    else:  # pragma: no cover - guarded by the registry above
        rows = []

    return {
        "key": report_key,
        **report,
        "rows": rows,
        "summary": build_summary({**report, "key": report_key}, rows),
    }


# ---------------------------------------------------------------------------
# CSRF helpers
# ---------------------------------------------------------------------------

def get_csrf_token() -> str:
    """Return the session CSRF token, creating it on first use."""
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------

def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get(
            "SECRET_KEY", "dev-secret-key-change-before-deploying"
        ),
        DATABASE=os.path.join(app.instance_path, "employee_management.db"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config:
        app.config.update(test_config)

    database.init_app(app)

    app.jinja_env.filters["pretty_date"] = pretty_date
    app.jinja_env.filters["initials"] = initials
    app.jinja_env.filters["status_class"] = status_class
    app.jinja_env.filters["type_class"] = type_class
    app.jinja_env.filters["qty"] = qty
    app.jinja_env.globals["csrf_token"] = get_csrf_token

    @app.context_processor
    def inject_layout_context() -> dict[str, object]:
        today = date.today()
        return {
            "current_date": today.strftime("%d %b %Y"),
            "current_year": today.year,
            "today_iso": today.isoformat(),
        }

    @app.before_request
    def csrf_protect():
        if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
            return None
        # Let Flask return its normal 404/405 for unmatched requests.
        if request.url_rule is None:
            return None
        expected = session.get(CSRF_SESSION_KEY)
        supplied = request.form.get(CSRF_FIELD, "")
        if (
            not expected
            or not supplied
            or not hmac.compare_digest(str(expected), str(supplied))
        ):
            abort(400)
        return None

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
        distribution = database.department_distribution()
        recent = database.recent_hires(limit=6)
        return render_template(
            "index.html",
            stats=stats,
            distribution=distribution,
            recent=recent,
        )

    # ------------------------------------------------------------------
    # Employees
    # ------------------------------------------------------------------

    @app.get("/employees")
    def employees():
        filters, page, per_page = validators.parse_employee_filters(request.args)
        rows, total = database.list_employees(filters, page=page, per_page=per_page)
        pagination = build_pagination("employees", page, per_page, total)
        return render_template(
            "employees.html",
            employees=rows,
            filters=filters,
            departments=database.list_department_options(),
            pagination=pagination,
            total=total,
        )

    @app.route("/employees/add", methods=["GET", "POST"])
    def add_employee():
        departments = database.list_department_options()

        if request.method == "POST":
            form_data = validators.extract_employee_form(request.form)
            errors = validators.validate_employee(form_data)

            if not errors:
                try:
                    payload = validators.employee_payload(form_data)
                    employee_id = database.create_employee(payload)
                except database.DuplicateRecordError as exc:
                    errors[exc.field or "email"] = str(exc)
                except database.BusinessRuleError as exc:
                    errors[exc.field or "_form"] = str(exc)
                else:
                    flash(
                        f"Employee “{form_data['first_name']} "
                        f"{form_data['last_name']}” was registered as "
                        f"{database.format_employee_code(employee_id)}.",
                        "success",
                    )
                    return redirect(
                        url_for("employee_detail", employee_id=employee_id)
                    )

            flash("Please review the highlighted fields and try again.", "danger")
            return (
                render_template(
                    "add_employee.html",
                    data=form_data,
                    errors=errors,
                    departments=departments,
                ),
                400,
            )

        return render_template(
            "add_employee.html",
            data=blank_employee_form(),
            errors={},
            departments=departments,
        )

    @app.get("/employees/<int:employee_id>")
    def employee_detail(employee_id: int):
        employee = database.get_employee(employee_id)
        if employee is None:
            abort(404)
        return render_template("employee_detail.html", employee=employee)

    @app.route("/employees/<int:employee_id>/edit", methods=["GET", "POST"])
    def edit_employee(employee_id: int):
        employee = database.get_employee(employee_id)
        if employee is None:
            abort(404)

        departments = database.list_department_options()

        if request.method == "POST":
            form_data = validators.extract_employee_form(request.form)
            errors = validators.validate_employee(form_data)

            if not errors:
                try:
                    database.update_employee(
                        employee_id, validators.employee_payload(form_data)
                    )
                except database.DuplicateRecordError as exc:
                    errors[exc.field or "email"] = str(exc)
                except database.BusinessRuleError as exc:
                    errors[exc.field or "_form"] = str(exc)
                else:
                    flash(
                        f"Employee “{form_data['first_name']} "
                        f"{form_data['last_name']}” was updated.",
                        "success",
                    )
                    return redirect(
                        url_for("employee_detail", employee_id=employee_id)
                    )

            flash("Please review the highlighted fields and try again.", "danger")
            return (
                render_template(
                    "edit_employee.html",
                    employee=employee,
                    data=form_data,
                    errors=errors,
                    departments=departments,
                ),
                400,
            )

        return render_template(
            "edit_employee.html",
            employee=employee,
            data=employee_form_values(employee),
            errors={},
            departments=departments,
        )

    @app.post("/employees/<int:employee_id>/delete")
    def delete_employee(employee_id: int):
        employee = database.get_employee(employee_id)
        if employee is None:
            abort(404)
        try:
            database.delete_employee(employee_id)
        except database.RecordNotFoundError:
            abort(404)
        flash(
            f"Employee “{employee['full_name']}” "
            f"({employee['employee_code']}) was deleted.",
            "success",
        )
        return redirect(url_for("employees"))

    # ------------------------------------------------------------------
    # Departments
    # ------------------------------------------------------------------

    @app.get("/departments")
    def departments():
        search = validators.parse_department_filters(request.args)
        department_rows = database.list_departments(search)
        edit_id = request.args.get("edit")

        if edit_id:
            try:
                edit_id_int = int(edit_id)
            except ValueError:
                abort(404)
            department = database.get_department(edit_id_int)
            if department is None:
                abort(404)
            return render_template(
                "departments.html",
                departments=department_rows,
                data=department_form_values(department),
                errors={},
                form_mode="edit",
                edit_id=edit_id_int,
                q=search,
            )

        return render_template(
            "departments.html",
            departments=department_rows,
            data=blank_department_form(),
            errors={},
            form_mode="add",
            edit_id=None,
            q=search,
        )

    @app.post("/departments/add")
    def add_department():
        form_data = validators.extract_department_form(request.form)
        errors = validators.validate_department(form_data)

        if not errors:
            try:
                database.create_department(
                    **validators.department_payload(form_data)
                )
            except database.DuplicateRecordError as exc:
                errors[exc.field or "department_code"] = str(exc)
            else:
                flash(
                    f"Department “{form_data['department_name']}” was added.",
                    "success",
                )
                return redirect(url_for("departments"))

        flash("Please review the highlighted fields and try again.", "danger")
        return (
            render_template(
                "departments.html",
                departments=database.list_departments(),
                data=form_data,
                errors=errors,
                form_mode="add",
                edit_id=None,
                q="",
            ),
            400,
        )

    @app.post("/departments/<int:department_id>/edit")
    def edit_department(department_id: int):
        department = database.get_department(department_id)
        if department is None:
            abort(404)

        form_data = validators.extract_department_form(request.form)
        errors = validators.validate_department(form_data)

        if not errors:
            try:
                database.update_department(
                    department_id, **validators.department_payload(form_data)
                )
            except database.DuplicateRecordError as exc:
                errors[exc.field or "department_code"] = str(exc)
            else:
                flash(
                    f"Department “{form_data['department_name']}” was updated.",
                    "success",
                )
                return redirect(url_for("departments"))

        flash("Please review the highlighted fields and try again.", "danger")
        return (
            render_template(
                "departments.html",
                departments=database.list_departments(),
                data=form_data,
                errors=errors,
                form_mode="edit",
                edit_id=department_id,
                q="",
            ),
            400,
        )

    @app.post("/departments/<int:department_id>/delete")
    def delete_department(department_id: int):
        try:
            database.delete_department(department_id)
        except database.RecordNotFoundError:
            abort(404)
        except database.BusinessRuleError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("departments"))

        flash("Department deleted successfully.", "success")
        return redirect(url_for("departments"))

    # ------------------------------------------------------------------
    # Reports
    # ------------------------------------------------------------------

    @app.get("/reports")
    def reports():
        report_key = request.args.get("report", "complete")
        if report_key not in REPORT_TYPES:
            report_key = "complete"

        filters, filter_errors = validators.parse_report_filters(request.args)
        if (
            report_key == "recently_joined"
            and not filter_errors
            and not filters["hire_from"]
            and not filters["hire_to"]
        ):
            today = date.today()
            filters["hire_from"] = (today - timedelta(days=30)).isoformat()
            filters["hire_to"] = today.isoformat()

        report = build_report(report_key, filters)
        return (
            render_template(
                "reports.html",
                report=report,
                report_types=REPORT_TYPES,
                departments=database.list_department_options(),
                filters=filters,
                filter_errors=filter_errors,
            ),
            400 if filter_errors else 200,
        )

    @app.get("/reports/export")
    def export_report():
        report_key = request.args.get("report", "complete")
        if report_key not in REPORT_TYPES:
            report_key = "complete"

        filters, filter_errors = validators.parse_report_filters(request.args)
        if filter_errors:
            abort(400)

        if (
            report_key == "recently_joined"
            and not filters["hire_from"]
            and not filters["hire_to"]
        ):
            today = date.today()
            filters["hire_from"] = (today - timedelta(days=30)).isoformat()
            filters["hire_to"] = today.isoformat()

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

        filename = f"employee_{report['key']}_{date.today():%Y%m%d}.csv"
        return Response(
            "﻿" + output.getvalue(),
            mimetype="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"'
            },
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
                message=(
                    "The request could not be processed. Please check the form "
                    "and try again."
                ),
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
