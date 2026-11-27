"""Flask application for the Auspify Library Management System."""

from __future__ import annotations

import csv
import io
import os
from datetime import date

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


# ---------------------------------------------------------------------------
# Presentation helpers
# ---------------------------------------------------------------------------


def record_code(prefix: str, value) -> str:
    try:
        return f"{prefix}-{int(value):04d}"
    except (TypeError, ValueError):
        return "—"


def code_filter(value, prefix: str) -> str:
    return record_code(prefix, value)


def pretty_date(value) -> str:
    if not value:
        return "—"
    text = str(value)[:10]
    try:
        return date.fromisoformat(text).strftime("%d %b %Y")
    except ValueError:
        return str(value)


def initials(name: str) -> str:
    parts = [part for part in (name or "").split() if part]
    return "".join(part[0] for part in parts[:2]).upper() or "?"


def status_class(value: str) -> str:
    cleaned = (value or "").strip().lower().replace(" ", "-")
    if cleaned in {"issued", "returned", "overdue", "returned-late"}:
        return cleaned
    return "neutral"


def csv_safe(value) -> str:
    """Neutralise spreadsheet formulas in exported cells."""
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


def blank_book_form() -> dict[str, str]:
    data = {field: "" for field in validators.BOOK_FORM_FIELDS}
    data["quantity"] = "1"
    return data


def book_form_values(book: dict) -> dict[str, str]:
    return {
        "isbn": book.get("isbn") or "",
        "title": book.get("title") or "",
        "author": book.get("author") or "",
        "publisher": book.get("publisher") or "",
        "publication_year": str(book.get("publication_year") or ""),
        "category": book.get("category") or "",
        "quantity": str(book.get("quantity") or ""),
        "description": book.get("description") or "",
    }


def blank_member_form() -> dict[str, str]:
    return {field: "" for field in validators.MEMBER_FORM_FIELDS}


def member_form_values(member: dict) -> dict[str, str]:
    return {
        "full_name": member.get("full_name") or "",
        "email": member.get("email") or "",
        "phone": member.get("phone") or "",
        "address": member.get("address") or "",
    }


def report_filters() -> dict:
    """Collect and sanitise the shared report query-string filters."""
    return {
        "q": request.args.get("q", "").strip(),
        "category": request.args.get("category", "").strip(),
        "status": request.args.get("status", "all").strip().lower(),
        "date_from": validators.normalise_date_filter(
            request.args.get("date_from", "")
        ),
        "date_to": validators.normalise_date_filter(
            request.args.get("date_to", "")
        ),
    }


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get(
            "SECRET_KEY", "dev-secret-key-change-before-deploying"
        ),
        DATABASE=os.path.join(app.instance_path, "library_management.db"),
    )
    if test_config:
        app.config.update(test_config)

    database.init_app(app)

    app.jinja_env.filters["code"] = code_filter
    app.jinja_env.filters["initials"] = initials
    app.jinja_env.filters["pretty_date"] = pretty_date
    app.jinja_env.filters["status_class"] = status_class

    @app.context_processor
    def inject_layout_context() -> dict[str, object]:
        today = date.today()
        return {
            "current_date": today.strftime("%d %b %Y"),
            "current_year": today.year,
            "today_iso": today.isoformat(),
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
        transactions = database.recent_transactions(limit=6)
        return render_template(
            "index.html", stats=stats, transactions=transactions
        )

    # ------------------------------------------------------------------
    # Books
    # ------------------------------------------------------------------

    @app.get("/books")
    def books():
        search = request.args.get("q", "").strip()
        category = request.args.get("category", "").strip()
        book_rows = database.list_books(search=search, category=category)
        return render_template(
            "books.html",
            books=book_rows,
            categories=database.list_categories(),
            q=search,
            category=category,
        )

    @app.route("/books/add", methods=["GET", "POST"])
    def add_book():
        if request.method == "POST":
            form_data = validators.extract_book_form(request.form)
            errors = validators.validate_book(form_data)

            if not errors and form_data["isbn"]:
                if database.get_book_by_isbn(form_data["isbn"]) is not None:
                    errors["isbn"] = "A book with this ISBN already exists."

            if not errors:
                try:
                    book_id = database.create_book(
                        validators.book_payload(form_data)
                    )
                except database.DuplicateISBNError as exc:
                    errors["isbn"] = str(exc)
                else:
                    flash(
                        f"Book {record_code('BK', book_id)} was added to the catalogue.",
                        "success",
                    )
                    return redirect(url_for("books"))

            return (
                render_template(
                    "add_book.html", data=form_data, errors=errors, book=None
                ),
                400,
            )

        return render_template(
            "add_book.html", data=blank_book_form(), errors={}, book=None
        )

    @app.route("/books/<int:book_id>/edit", methods=["GET", "POST"])
    def edit_book(book_id: int):
        book = database.get_book(book_id)
        if book is None:
            abort(404)

        if request.method == "POST":
            form_data = validators.extract_book_form(request.form)
            errors = validators.validate_book(form_data)

            if not errors and form_data["isbn"]:
                existing = database.get_book_by_isbn(form_data["isbn"])
                if existing is not None and existing["id"] != book_id:
                    errors["isbn"] = "Another book already uses this ISBN."

            if not errors:
                try:
                    updated = database.update_book(
                        book_id, validators.book_payload(form_data)
                    )
                except database.DuplicateISBNError as exc:
                    errors["isbn"] = str(exc)
                except database.BusinessRuleError as exc:
                    errors["quantity"] = str(exc)
                else:
                    if not updated:
                        abort(404)
                    flash(
                        f"Book {record_code('BK', book_id)} was updated.",
                        "success",
                    )
                    return redirect(url_for("books"))

            book = database.get_book(book_id)
            return (
                render_template(
                    "edit_book.html", data=form_data, errors=errors, book=book
                ),
                400,
            )

        return render_template(
            "edit_book.html",
            data=book_form_values(book),
            errors={},
            book=book,
        )

    @app.post("/books/<int:book_id>/delete")
    def delete_book(book_id: int):
        try:
            deleted = database.delete_book(book_id)
        except database.BusinessRuleError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("books"))

        if not deleted:
            abort(404)

        flash(f"Book {record_code('BK', book_id)} was deleted.", "success")
        return redirect(url_for("books"))

    # ------------------------------------------------------------------
    # Members
    # ------------------------------------------------------------------

    @app.get("/members")
    def members():
        search = request.args.get("q", "").strip()
        member_rows = database.list_members(search=search)
        return render_template(
            "members.html", members=member_rows, q=search
        )

    @app.route("/members/add", methods=["GET", "POST"])
    def add_member():
        if request.method == "POST":
            form_data = validators.extract_member_form(request.form)
            errors = validators.validate_member(form_data)

            if not errors and database.get_member_by_email(form_data["email"]):
                errors["email"] = "A member with this email address already exists."

            if not errors:
                try:
                    member_id = database.create_member(
                        validators.member_payload(form_data)
                    )
                except database.DuplicateEmailError as exc:
                    errors["email"] = str(exc)
                else:
                    flash(
                        f"Member {record_code('MB', member_id)} was registered.",
                        "success",
                    )
                    return redirect(url_for("members"))

            return (
                render_template(
                    "add_member.html", data=form_data, errors=errors, member=None
                ),
                400,
            )

        return render_template(
            "add_member.html", data=blank_member_form(), errors={}, member=None
        )

    @app.route("/members/<int:member_id>/edit", methods=["GET", "POST"])
    def edit_member(member_id: int):
        member = database.get_member(member_id)
        if member is None:
            abort(404)

        if request.method == "POST":
            form_data = validators.extract_member_form(request.form)
            errors = validators.validate_member(form_data)

            if not errors:
                existing = database.get_member_by_email(form_data["email"])
                if existing is not None and existing["id"] != member_id:
                    errors["email"] = (
                        "Another member already uses this email address."
                    )

            if not errors:
                try:
                    updated = database.update_member(
                        member_id, validators.member_payload(form_data)
                    )
                except database.DuplicateEmailError as exc:
                    errors["email"] = str(exc)
                else:
                    if not updated:
                        abort(404)
                    flash(
                        f"Member {record_code('MB', member_id)} was updated.",
                        "success",
                    )
                    return redirect(url_for("members"))

            member = database.get_member(member_id)
            return (
                render_template(
                    "edit_member.html",
                    data=form_data,
                    errors=errors,
                    member=member,
                ),
                400,
            )

        return render_template(
            "edit_member.html",
            data=member_form_values(member),
            errors={},
            member=member,
        )

    @app.post("/members/<int:member_id>/delete")
    def delete_member(member_id: int):
        try:
            deleted = database.delete_member(member_id)
        except database.BusinessRuleError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("members"))

        if not deleted:
            abort(404)

        flash(f"Member {record_code('MB', member_id)} was deleted.", "success")
        return redirect(url_for("members"))

    # ------------------------------------------------------------------
    # Circulation: issue and return
    # ------------------------------------------------------------------

    @app.route("/loans/issue", methods=["GET", "POST"])
    def issue_book():
        if request.method == "POST":
            form_data = validators.extract_issue_form(request.form)
            errors = validators.validate_issue(form_data)

            if not errors:
                try:
                    transaction_id = database.issue_book(
                        validators.issue_payload(form_data)
                    )
                except database.BusinessRuleError as exc:
                    message = str(exc)
                    if "member" in message.lower():
                        errors["member_id"] = message
                    elif "book" in message.lower():
                        errors["book_id"] = message
                    else:
                        errors["form"] = message
                else:
                    flash(
                        f"Transaction {record_code('TXN', transaction_id)} created. "
                        "The book is now on loan.",
                        "success",
                    )
                    return redirect(url_for("issued_books"))

            return (
                render_template(
                    "issue_book.html",
                    data=form_data,
                    errors=errors,
                    members=database.list_members(),
                    books=database.list_books(),
                    today=date.today().isoformat(),
                    default_due=validators.default_due_date(
                        form_data.get("issue_date")
                    ),
                ),
                400,
            )

        preview_book_id = request.args.get("book_id", "").strip()
        form_data = {
            "member_id": "",
            "book_id": preview_book_id if preview_book_id.isdigit() else "",
            "issue_date": date.today().isoformat(),
            "due_date": validators.default_due_date(),
        }
        return render_template(
            "issue_book.html",
            data=form_data,
            errors={},
            members=database.list_members(),
            books=database.list_books(),
            today=date.today().isoformat(),
            default_due=validators.default_due_date(),
        )

    @app.get("/loans")
    def issued_books():
        search = request.args.get("q", "").strip()
        loans = database.list_active_loans(search=search)
        return render_template(
            "issued_books.html",
            loans=loans,
            q=search,
            today=date.today().isoformat(),
        )

    @app.post("/loans/<int:transaction_id>/return")
    def return_book(transaction_id: int):
        transaction = database.get_transaction(transaction_id)
        if transaction is None:
            abort(404)

        return_date = request.form.get("return_date", "").strip()
        error = validators.validate_return_date(
            return_date, transaction["issue_date"]
        )
        if error:
            flash(error, "danger")
            return redirect(
                url_for("issued_books", q=request.args.get("q", "").strip())
            )

        try:
            database.return_book(transaction_id, return_date)
        except database.BusinessRuleError as exc:
            flash(str(exc), "danger")
        else:
            flash(
                f"Transaction {record_code('TXN', transaction_id)} was returned "
                f"on {pretty_date(return_date)}.",
                "success",
            )
        return redirect(
            url_for("issued_books", q=request.args.get("q", "").strip())
        )

    # ------------------------------------------------------------------
    # Reports and CSV export
    # ------------------------------------------------------------------

    @app.get("/reports")
    def reports():
        report_type = request.args.get("report", "inventory").strip().lower()
        if report_type not in database.REPORT_DEFINITIONS:
            report_type = "inventory"
        report = database.get_report(report_type, report_filters())
        return render_template(
            "reports.html",
            report=report,
            report_definitions=database.REPORT_DEFINITIONS,
            categories=database.list_categories(),
        )

    @app.get("/reports/export")
    def export_report():
        report_type = request.args.get("report", "inventory").strip().lower()
        if report_type not in database.REPORT_DEFINITIONS:
            report_type = "inventory"
        report = database.get_report(report_type, report_filters())

        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow([column["label"] for column in report["columns"]])
        for row in report["rows"]:
            values = []
            for column in report["columns"]:
                value = row.get(column["key"], "")
                if column.get("type") == "code" and value not in (None, ""):
                    value = record_code(column["prefix"], value)
                values.append(csv_safe(value))
            writer.writerow(values)

        filename = f"library_{report['key']}_{date.today():%Y%m%d}.csv"
        return Response(
            buffer.getvalue(),
            content_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"'
            },
        )

    # ------------------------------------------------------------------
    # Error pages
    # ------------------------------------------------------------------

    @app.errorhandler(404)
    def not_found(error):
        return render_template("404.html"), 404

    @app.errorhandler(405)
    def method_not_allowed(error):
        return render_template("405.html"), 405

    @app.errorhandler(500)
    def internal_server_error(error):
        return render_template("500.html"), 500

    return app


if __name__ == "__main__":
    create_app().run(debug=True)
