"""Flask application for the EduManage Student Management System.

Run locally with:

    python app.py

The application is built with an app factory (``create_app``) so the test
suite can create isolated instances backed by temporary databases.
"""

from __future__ import annotations

import os
from datetime import date, datetime

from flask import Flask, abort, flash, redirect, render_template, request, url_for

import database
from database import DuplicateEmailError
from validators import extract_student_form, validate_student


# ---------------------------------------------------------------------------
# Template helpers
# ---------------------------------------------------------------------------


def format_student_id(student_id: int | str) -> str:
    """Turn a numeric database id into the public code, e.g. ``STU-0001``."""
    try:
        return f"STU-{int(student_id):04d}"
    except (TypeError, ValueError):
        return str(student_id)


def initials(full_name: str) -> str:
    """Build two-letter initials for avatar circles."""
    parts = [part for part in str(full_name).split() if part]
    return "".join(part[0] for part in parts[:2]).upper() or "?"


def pretty_date(value: object) -> str:
    """Format an ISO date or SQLite timestamp as ``27 Nov 2026``."""
    if not value:
        return "—"
    text = str(value)[:10]
    try:
        return datetime.strptime(text, "%Y-%m-%d").strftime("%d %b %Y")
    except ValueError:
        return str(value)


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get(
            "SECRET_KEY", "dev-secret-key-change-before-deploying"
        ),
        DATABASE=os.path.join(app.instance_path, "student_management.db"),
    )
    if test_config:
        app.config.update(test_config)

    database.init_app(app)

    app.jinja_env.filters["student_code"] = format_student_id
    app.jinja_env.filters["initials"] = initials
    app.jinja_env.filters["pretty_date"] = pretty_date

    @app.context_processor
    def inject_layout_context() -> dict[str, object]:
        today = date.today()
        return {
            "current_date": today.strftime("%d %b %Y"),
            "current_year": today.year,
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
        stats = {
            "total_students": database.count_students(),
            "total_courses": database.count_courses(),
            "new_this_month": database.count_students_this_month(),
        }
        return render_template(
            "index.html",
            stats=stats,
            recent_students=database.recent_students(limit=5),
        )

    # ------------------------------------------------------------------
    # Read / search
    # ------------------------------------------------------------------

    @app.get("/students")
    def students():
        query = (request.args.get("q") or "").strip()
        return render_template(
            "students.html",
            students=database.list_students(query or None),
            query=query,
        )

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------

    @app.route("/students/add", methods=["GET", "POST"])
    def add_student():
        today = date.today().isoformat()

        if request.method == "POST":
            form_data = extract_student_form(request.form)
            errors = validate_student(form_data)

            if not errors and database.get_student_by_email(form_data["email"]):
                errors["email"] = "A student with this email address already exists."

            if errors:
                return (
                    render_template(
                        "add_student.html",
                        student=form_data,
                        errors=errors,
                        today=today,
                    ),
                    400,
                )

            try:
                student_id = database.create_student(form_data)
            except DuplicateEmailError:
                errors["email"] = "A student with this email address already exists."
                return (
                    render_template(
                        "add_student.html",
                        student=form_data,
                        errors=errors,
                        today=today,
                    ),
                    400,
                )

            flash(
                f"Student {format_student_id(student_id)} was registered successfully.",
                "success",
            )
            return redirect(url_for("students"))

        return render_template(
            "add_student.html",
            student=extract_student_form({}),
            errors={},
            today=today,
        )

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    @app.route("/students/<int:student_id>/edit", methods=["GET", "POST"])
    def edit_student(student_id: int):
        record = database.get_student(student_id)
        if record is None:
            abort(404)
        today = date.today().isoformat()

        if request.method == "POST":
            form_data = extract_student_form(request.form)
            errors = validate_student(form_data)

            if not errors:
                match = database.get_student_by_email(form_data["email"])
                if match and match["id"] != student_id:
                    errors["email"] = (
                        "A student with this email address already exists."
                    )

            if errors:
                return (
                    render_template(
                        "edit_student.html",
                        student=form_data,
                        record=record,
                        errors=errors,
                        today=today,
                    ),
                    400,
                )

            try:
                updated = database.update_student(student_id, form_data)
            except DuplicateEmailError:
                errors["email"] = "A student with this email address already exists."
                return (
                    render_template(
                        "edit_student.html",
                        student=form_data,
                        record=record,
                        errors=errors,
                        today=today,
                    ),
                    400,
                )

            if not updated:
                abort(404)

            flash(
                f"Student {format_student_id(student_id)} was updated successfully.",
                "success",
            )
            return redirect(url_for("students"))

        return render_template(
            "edit_student.html",
            student=record,
            record=record,
            errors={},
            today=today,
        )

    # ------------------------------------------------------------------
    # Delete (POST only: a destructive action must not be triggerable by a link)
    # ------------------------------------------------------------------

    @app.post("/students/<int:student_id>/delete")
    def delete_student(student_id: int):
        if not database.delete_student(student_id):
            abort(404)
        flash(
            f"Student {format_student_id(student_id)} was deleted successfully.",
            "success",
        )
        return redirect(url_for("students"))

    # ------------------------------------------------------------------
    # Error handlers
    # ------------------------------------------------------------------

    @app.errorhandler(404)
    def page_not_found(error):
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
