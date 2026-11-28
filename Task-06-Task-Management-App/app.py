"""Flask application for the Auspify Task Management App."""

from __future__ import annotations

import csv
import hmac
import io
import logging
import math
import os
import secrets
from datetime import date, datetime, timedelta
from functools import wraps
from urllib.parse import urlparse

from flask import (
    Flask,
    Response,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

import database
import validators

CSRF_SESSION_KEY = "_csrf_token"
CSRF_FIELD = "csrf_token"
SESSION_USER_KEY = "_user_id"

_DUMMY_PASSWORD_HASH: str | None = None


# ---------------------------------------------------------------------------
# Presentation helpers
# ---------------------------------------------------------------------------

def initials(value) -> str:
    parts = (value or "").split()
    if not parts:
        return "?"
    return "".join(part[0] for part in parts[:2]).upper()


def pretty_date(value) -> str:
    return database.format_local_date(value)


def pretty_datetime(value) -> str:
    return database.format_local_datetime(value, include_time=True)


def qty(value) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "—"


def percentage_display(value) -> str:
    try:
        return f"{float(value):.1f}"
    except (TypeError, ValueError):
        return "0.0"


def task_status_label(value: str) -> str:
    return {
        "todo": "To do",
        "in_progress": "In progress",
        "completed": "Completed",
    }.get((value or "").strip().lower(), "—")


def task_status_class(value: str) -> str:
    return {
        "todo": "todo",
        "in_progress": "in-progress",
        "completed": "completed",
    }.get((value or "").strip().lower(), "neutral")


def priority_label(value: str) -> str:
    return {
        "low": "Low",
        "medium": "Medium",
        "high": "High",
    }.get((value or "").strip().lower(), "—")


def priority_class(value: str) -> str:
    return {
        "low": "low",
        "medium": "medium",
        "high": "high",
    }.get((value or "").strip().lower(), "neutral")


def due_state(task: dict, today: date | None = None) -> str:
    if task.get("status") == "completed":
        return "completed"
    raw = task.get("due_date")
    if not raw:
        return "none"
    try:
        due = date.fromisoformat(raw)
    except (TypeError, ValueError):
        return "none"
    today = today or date.today()
    if due < today:
        return "overdue"
    if due == today:
        return "today"
    if due <= today + timedelta(days=3):
        return "soon"
    return "later"


def due_label(task: dict, today: date | None = None) -> str:
    if task.get("status") == "completed":
        return "Completed"
    raw = task.get("due_date")
    if not raw:
        return "No due date"
    try:
        due = date.fromisoformat(raw)
    except (TypeError, ValueError):
        return "No due date"
    today = today or date.today()
    delta = (due - today).days
    if delta == 0:
        return "Due today"
    if delta == 1:
        return "Due tomorrow"
    if delta == -1:
        return "Overdue by 1 day"
    if delta < 0:
        return f"Overdue by {abs(delta)} days"
    return f"Due {database.format_local_date(due)}"


def greeting_for(hour: int) -> str:
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


def csv_safe(value) -> str:
    """Neutralise spreadsheet formulas in exported text cells."""
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


def build_pagination(
    endpoint: str, page: int, per_page: int, total: int, label: str = "tasks"
) -> dict:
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
        "start_index": (page - 1) * per_page + 1 if total else 0,
        "end_index": min(page * per_page, total),
        "has_previous": page > 1,
        "has_next": page < total_pages,
        "previous_url": page_url(page - 1) if page > 1 else None,
        "next_url": page_url(page + 1) if page < total_pages else None,
        "page_links": page_links,
        "label": label,
    }


def safe_next(target: str | None) -> str | None:
    """Allow only local absolute paths as redirect destinations."""
    if not target:
        return None
    target = target.strip()
    if not target.startswith("/") or target.startswith("//") or "\\" in target:
        return None
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc:
        return None
    return target


def _dummy_password_hash() -> str:
    global _DUMMY_PASSWORD_HASH
    if _DUMMY_PASSWORD_HASH is None:
        _DUMMY_PASSWORD_HASH = generate_password_hash(
            "dummy-password-used-only-for-timing"
        )
    return _DUMMY_PASSWORD_HASH


def _login_redirect():
    target = request.full_path if request.query_string else request.path
    return redirect(url_for("login", next=target))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if getattr(g, "user", None) is None:
            flash("Please log in to continue.", "info")
            return _login_redirect()
        return view(*args, **kwargs)

    return wrapped


def _redirect_back(default_endpoint: str = "tasks", **values):
    target = safe_next(request.form.get("next")) or safe_next(
        request.args.get("next")
    )
    if target:
        return redirect(target)
    return redirect(url_for(default_endpoint, **values))


# ---------------------------------------------------------------------------
# CSRF helpers
# ---------------------------------------------------------------------------

def get_csrf_token() -> str:
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


def _csrf_is_valid() -> bool:
    expected = session.get(CSRF_SESSION_KEY)
    supplied = request.form.get(CSRF_FIELD, "")
    if not expected or not supplied:
        return False
    return hmac.compare_digest(str(expected), str(supplied))


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------

def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get(
            "SECRET_KEY", "dev-secret-key-change-before-deploying"
        ),
        DATABASE=os.path.join(app.instance_path, "task_management.db"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config:
        app.config.update(test_config)

    database.init_app(app)

    app.jinja_env.filters["initials"] = initials
    app.jinja_env.filters["pretty_date"] = pretty_date
    app.jinja_env.filters["pretty_datetime"] = pretty_datetime
    app.jinja_env.filters["qty"] = qty
    app.jinja_env.filters["percentage"] = percentage_display
    app.jinja_env.filters["task_status_label"] = task_status_label
    app.jinja_env.filters["task_status_class"] = task_status_class
    app.jinja_env.filters["priority_label"] = priority_label
    app.jinja_env.filters["priority_class"] = priority_class
    app.jinja_env.filters["due_state"] = due_state
    app.jinja_env.filters["due_label"] = due_label
    app.jinja_env.globals["csrf_token"] = get_csrf_token

    @app.context_processor
    def inject_layout_context() -> dict[str, object]:
        today = date.today()
        return {
            "current_user": getattr(g, "user", None),
            "current_date": today.strftime("%d %b %Y"),
            "current_year": today.year,
            "today_iso": today.isoformat(),
        }

    @app.before_request
    def load_user_and_protect():
        user_id = session.get(SESSION_USER_KEY)
        g.user = database.get_user_by_id(user_id) if user_id else None
        if user_id and g.user is None:
            session.clear()

        if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
            return None
        if request.url_rule is None:
            return None
        if not _csrf_is_valid():
            abort(400)
        return None

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if getattr(g, "user", None) and response.mimetype == "text/html":
            response.headers["Cache-Control"] = "no-store"
        return response

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if getattr(g, "user", None):
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            data = validators.extract_login_form(request.form)
            errors = validators.validate_login(data)
            if not errors:
                user = database.get_user_by_email(data["email"])
                if user is None:
                    check_password_hash(_dummy_password_hash(), data["password"])
                    valid = False
                else:
                    valid = check_password_hash(
                        user["password_hash"], data["password"]
                    )
                if valid and user is not None:
                    next_url = safe_next(data.get("next"))
                    session.clear()
                    session[SESSION_USER_KEY] = user["id"]
                    session[CSRF_SESSION_KEY] = secrets.token_urlsafe(32)
                    flash(f"Welcome back, {user['full_name']}.", "success")
                    return redirect(next_url or url_for("dashboard"))
                errors["_form"] = "Invalid email address or password."
            flash("Please review the highlighted fields and try again.", "danger")
            return render_template("login.html", data=data, errors=errors), 400

        data = validators.blank_login_form()
        data["next"] = safe_next(request.args.get("next")) or ""
        return render_template("login.html", data=data, errors={})

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if getattr(g, "user", None):
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            data = validators.extract_registration_form(request.form)
            errors = validators.validate_registration(data)
            if not errors:
                try:
                    database.create_user(
                        data["full_name"],
                        data["email"],
                        generate_password_hash(data["password"]),
                    )
                except database.DuplicateRecordError as exc:
                    errors[exc.field or "email"] = str(exc)
                else:
                    flash(
                        "Your account was created. Please log in to continue.",
                        "success",
                    )
                    return redirect(url_for("login"))
            flash("Please review the highlighted fields and try again.", "danger")
            return render_template("register.html", data=data, errors=errors), 400

        return render_template(
            "register.html", data=validators.blank_registration_form(), errors={}
        )

    @app.post("/logout")
    def logout():
        session.clear()
        flash("You have been logged out.", "info")
        return redirect(url_for("login"))

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------

    @app.get("/")
    @login_required
    def dashboard():
        today = date.today()
        user_id = g.user["id"]
        stats = database.dashboard_stats(user_id, today)
        return render_template(
            "dashboard.html",
            stats=stats,
            overdue=database.overdue_tasks(user_id, today, limit=4),
            due_today=database.due_today_tasks(user_id, today, limit=4),
            upcoming=database.upcoming_tasks(user_id, today, limit=6),
            recent=database.recent_tasks(user_id, limit=5),
            projects=database.list_projects(user_id, include_archived=False),
            greeting=greeting_for(datetime.now().hour),
            first_name=(g.user["full_name"].split() or ["there"])[0],
        )

    # ------------------------------------------------------------------
    # Tasks
    # ------------------------------------------------------------------

    @app.get("/tasks")
    @login_required
    def tasks():
        parsed = validators.parse_task_filters(request.args)
        rows, total = database.list_tasks(
            g.user["id"],
            parsed["filters"],
            parsed["sort"],
            parsed["direction"],
            parsed["page"],
            parsed["per_page"],
        )
        pagination = build_pagination(
            "tasks", parsed["page"], parsed["per_page"], total, "tasks"
        )
        return render_template(
            "tasks.html",
            tasks=rows,
            pagination=pagination,
            filters=parsed["filters"],
            sort=parsed["sort"],
            direction=parsed["direction"],
            per_page=parsed["per_page"],
            projects=database.list_projects(g.user["id"], include_archived=True),
            active_filters=validators.has_active_filters(parsed["filters"]),
            export_url=url_for("export_tasks", **request.args.to_dict()),
        )

    @app.get("/tasks/<int:task_id>")
    @login_required
    def task_detail(task_id: int):
        task = database.get_task(g.user["id"], task_id)
        if task is None:
            abort(404)
        return render_template("task_detail.html", task=task)

    @app.route("/tasks/add", methods=["GET", "POST"])
    @login_required
    def task_add():
        projects = database.list_projects(g.user["id"], include_archived=True)
        project_ids = {int(project["id"]) for project in projects}

        if request.method == "POST":
            data = validators.extract_task_form(request.form)
            errors = validators.validate_task(data, project_ids)
            if not errors:
                try:
                    task_id = database.create_task(
                        g.user["id"], validators.task_payload(data)
                    )
                except database.BusinessRuleError as exc:
                    errors[exc.field or "_form"] = str(exc)
                else:
                    flash("Task created successfully.", "success")
                    return redirect(url_for("task_detail", task_id=task_id))
            flash("Please review the highlighted fields and try again.", "danger")
            return (
                render_template(
                    "task_form.html",
                    mode="add",
                    data=data,
                    errors=errors,
                    projects=projects,
                ),
                400,
            )

        return render_template(
            "task_form.html",
            mode="add",
            data=validators.blank_task_form(),
            errors={},
            projects=projects,
        )

    @app.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
    @login_required
    def task_edit(task_id: int):
        task = database.get_task(g.user["id"], task_id)
        if task is None:
            abort(404)
        projects = database.list_projects(g.user["id"], include_archived=True)
        project_ids = {int(project["id"]) for project in projects}

        if request.method == "POST":
            data = validators.extract_task_form(request.form)
            errors = validators.validate_task(data, project_ids)
            if not errors:
                try:
                    database.update_task(
                        g.user["id"], task_id, validators.task_payload(data)
                    )
                except database.RecordNotFoundError:
                    abort(404)
                except database.BusinessRuleError as exc:
                    errors[exc.field or "_form"] = str(exc)
                else:
                    flash("Task updated successfully.", "success")
                    return redirect(url_for("task_detail", task_id=task_id))
            flash("Please review the highlighted fields and try again.", "danger")
            return (
                render_template(
                    "task_form.html",
                    mode="edit",
                    task=task,
                    data=data,
                    errors=errors,
                    projects=projects,
                ),
                400,
            )

        data = {
            "title": task["title"],
            "description": task["description"],
            "project_id": str(task["project_id"] or ""),
            "priority": task["priority"],
            "status": task["status"],
            "due_date": task["due_date"] or "",
        }
        return render_template(
            "task_form.html",
            mode="edit",
            task=task,
            data=data,
            errors={},
            projects=projects,
        )

    @app.post("/tasks/<int:task_id>/complete")
    @login_required
    def task_complete(task_id: int):
        try:
            database.set_task_status(g.user["id"], task_id, "completed")
        except database.RecordNotFoundError:
            abort(404)
        flash("Task marked as complete.", "success")
        return _redirect_back()

    @app.post("/tasks/<int:task_id>/reopen")
    @login_required
    def task_reopen(task_id: int):
        try:
            database.set_task_status(g.user["id"], task_id, "todo")
        except database.RecordNotFoundError:
            abort(404)
        flash("Task reopened.", "info")
        return _redirect_back()

    @app.post("/tasks/<int:task_id>/delete")
    @login_required
    def task_delete(task_id: int):
        try:
            database.delete_task(g.user["id"], task_id)
        except database.RecordNotFoundError:
            abort(404)
        flash("Task deleted.", "success")
        return redirect(url_for("tasks"))

    # ------------------------------------------------------------------
    # Projects
    # ------------------------------------------------------------------

    @app.get("/projects")
    @login_required
    def projects():
        return render_template(
            "projects.html",
            projects=database.list_projects(g.user["id"], include_archived=True),
        )

    @app.route("/projects/add", methods=["GET", "POST"])
    @login_required
    def project_add():
        if request.method == "POST":
            data = validators.extract_project_form(request.form)
            errors = validators.validate_project(data)
            if not errors:
                try:
                    database.create_project(
                        g.user["id"], validators.project_payload(data)
                    )
                except database.DuplicateRecordError as exc:
                    errors[exc.field or "name"] = str(exc)
                else:
                    flash("Project created successfully.", "success")
                    return redirect(url_for("projects"))
            flash("Please review the highlighted fields and try again.", "danger")
            return (
                render_template(
                    "project_form.html",
                    mode="add",
                    data=data,
                    errors=errors,
                    colors=validators.PROJECT_COLORS,
                ),
                400,
            )

        return render_template(
            "project_form.html",
            mode="add",
            data=validators.blank_project_form(),
            errors={},
            colors=validators.PROJECT_COLORS,
        )

    @app.route("/projects/<int:project_id>/edit", methods=["GET", "POST"])
    @login_required
    def project_edit(project_id: int):
        project = database.get_project(g.user["id"], project_id)
        if project is None:
            abort(404)

        if request.method == "POST":
            data = validators.extract_project_form(request.form)
            errors = validators.validate_project(data)
            if not errors:
                try:
                    database.update_project(
                        g.user["id"],
                        project_id,
                        validators.project_payload(data),
                    )
                except database.RecordNotFoundError:
                    abort(404)
                except database.DuplicateRecordError as exc:
                    errors[exc.field or "name"] = str(exc)
                else:
                    flash("Project updated successfully.", "success")
                    return redirect(url_for("projects"))
            flash("Please review the highlighted fields and try again.", "danger")
            return (
                render_template(
                    "project_form.html",
                    mode="edit",
                    project=project,
                    data=data,
                    errors=errors,
                    colors=validators.PROJECT_COLORS,
                ),
                400,
            )

        data = {
            "name": project["name"],
            "description": project["description"],
            "color": project["color"],
        }
        return render_template(
            "project_form.html",
            mode="edit",
            project=project,
            data=data,
            errors={},
            colors=validators.PROJECT_COLORS,
        )

    @app.post("/projects/<int:project_id>/archive")
    @login_required
    def project_archive(project_id: int):
        archived = request.form.get("archived") == "1"
        try:
            database.set_project_archived(g.user["id"], project_id, archived)
        except database.RecordNotFoundError:
            abort(404)
        flash(
            "Project archived. Its tasks are unchanged."
            if archived
            else "Project restored.",
            "info",
        )
        return redirect(url_for("projects"))

    @app.post("/projects/<int:project_id>/delete")
    @login_required
    def project_delete(project_id: int):
        try:
            database.delete_project(g.user["id"], project_id)
        except database.RecordNotFoundError:
            abort(404)
        flash("Project deleted. Its tasks are now unassigned.", "success")
        return redirect(url_for("projects"))

    # ------------------------------------------------------------------
    # Reports and CSV export
    # ------------------------------------------------------------------

    @app.get("/reports")
    @login_required
    def reports():
        return render_template(
            "reports.html",
            stats=database.report_stats(g.user["id"], date.today()),
            export_url=url_for("export_tasks"),
        )

    @app.get("/reports/export.csv")
    @login_required
    def export_tasks():
        parsed = validators.parse_task_filters(request.args)
        rows = database.list_all_tasks(
            g.user["id"],
            parsed["filters"],
            parsed["sort"],
            parsed["direction"],
            today=date.today(),
        )

        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            [
                "Task ID",
                "Title",
                "Project",
                "Priority",
                "Status",
                "Due date",
                "Completed at",
                "Created at",
                "Description",
            ]
        )
        for task in rows:
            writer.writerow(
                [
                    task["id"],
                    csv_safe(task["title"]),
                    csv_safe(task.get("project_name") or "No project"),
                    priority_label(task["priority"]),
                    task_status_label(task["status"]),
                    task.get("due_date") or "",
                    database.format_local_datetime(task.get("completed_at")),
                    database.format_local_datetime(task.get("created_at")),
                    csv_safe(task.get("description") or ""),
                ]
            )

        filename = f"auspify-tasks-{date.today().isoformat()}.csv"
        return Response(
            "﻿" + buffer.getvalue(),
            content_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    # ------------------------------------------------------------------
    # Error handlers
    # ------------------------------------------------------------------

    def render_error(code: int, title: str, message: str):
        return render_template(
            "error.html", code=code, title=title, message=message
        ), code

    @app.errorhandler(400)
    def bad_request(error):  # noqa: ARG001
        return render_error(
            400,
            "Bad request",
            "The request could not be processed. Please return and try again.",
        )

    @app.errorhandler(403)
    def forbidden(error):  # noqa: ARG001
        return render_error(
            403, "Access denied", "You do not have permission to view this page."
        )

    @app.errorhandler(404)
    def not_found(error):  # noqa: ARG001
        return render_error(
            404,
            "Page not found",
            "The page or record you requested does not exist.",
        )

    @app.errorhandler(405)
    def method_not_allowed(error):  # noqa: ARG001
        return render_error(
            405,
            "Method not allowed",
            "That action is not available on this page.",
        )

    @app.errorhandler(500)
    def server_error(error):
        logging.getLogger(__name__).exception(
            "Unhandled application error: %s", error
        )
        return render_error(
            500,
            "Something went wrong",
            "An unexpected error occurred. Please try again.",
        )

    return app


if __name__ == "__main__":
    create_app().run(debug=True)
