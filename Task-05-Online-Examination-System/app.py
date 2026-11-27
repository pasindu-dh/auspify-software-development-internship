"""Flask application for the Auspify Online Examination System."""

from __future__ import annotations

import csv
import hmac
import io
import math
import os
import secrets
from datetime import date
from functools import wraps
from urllib.parse import urlparse

from flask import (
    Flask,
    Response,
    abort,
    flash,
    g,
    jsonify,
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
    return database.format_local_datetime(value, include_time=False)


def pretty_datetime(value) -> str:
    return database.format_local_datetime(value, include_time=True)


def duration_label(value) -> str:
    try:
        return f"{int(value)} min"
    except (TypeError, ValueError):
        return "—"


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


def exam_status_class(value: str) -> str:
    normalised = (value or "").strip().lower()
    return normalised if normalised in {"draft", "published", "closed"} else "neutral"


def attempt_status_class(value: str) -> str:
    normalised = (value or "").strip().lower().replace("_", "-")
    return (
        normalised
        if normalised in {"in-progress", "submitted", "auto", "manual"}
        else "neutral"
    )


def outcome_class(value) -> str:
    if value is True or value == 1:
        return "passed"
    if value is False or value == 0:
        return "failed"
    return "neutral"


def csv_safe(value) -> str:
    """Neutralise spreadsheet formulas in exported text cells."""
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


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
        "start_index": ((page - 1) * per_page + 1) if total else 0,
        "end_index": min(page * per_page, total) if total else 0,
    }


def exam_availability(exam: dict, now=None) -> dict:
    now = now or database.utc_now()
    status = exam.get("status")
    if status == "draft":
        return {"code": "draft", "label": "Draft", "class": "draft"}
    if status == "closed":
        return {"code": "closed", "label": "Closed", "class": "closed"}

    starts = database.parse_utc(exam.get("available_from"))
    ends = database.parse_utc(exam.get("available_until"))
    if starts is not None and now < starts:
        return {"code": "upcoming", "label": "Upcoming", "class": "upcoming"}
    if ends is not None and now >= ends:
        return {"code": "ended", "label": "Window ended", "class": "ended"}
    return {"code": "available", "label": "Available now", "class": "available"}


def decorate_exam_rows(rows: list[dict], now=None) -> list[dict]:
    now = now or database.utc_now()
    for exam in rows:
        exam["availability"] = exam_availability(exam, now)
        attempt_status = exam.get("attempt_status")
        if attempt_status == "in_progress":
            exam["card_state"] = {
                "code": "in_progress",
                "label": "In progress",
                "class": "in-progress",
            }
        elif attempt_status == "submitted":
            passed = bool(exam.get("attempt_passed"))
            exam["card_state"] = {
                "code": "passed" if passed else "failed",
                "label": "Passed" if passed else "Failed",
                "class": "passed" if passed else "failed",
            }
        else:
            exam["card_state"] = dict(exam["availability"])
        exam["can_start"] = (
            exam["availability"]["code"] == "available"
            and not attempt_status
            and int(exam.get("question_count") or 0) > 0
        )
        exam["is_locked"] = (
            exam.get("status") == "closed"
            or int(exam.get("attempt_count") or 0) > 0
        )
    return rows


def time_taken_label(attempt: dict) -> str:
    started = database.parse_utc(attempt.get("started_at"))
    submitted = database.parse_utc(attempt.get("submitted_at"))
    if started is None or submitted is None:
        return "—"
    seconds = max(0, int((submitted - started).total_seconds()))
    return f"{seconds // 60} min {seconds % 60} sec"


def result_label(row: dict) -> str:
    if row.get("status") == "in_progress":
        return "In progress"
    return "Passed" if row.get("passed") else "Failed"


def submission_label(value: str | None) -> str:
    if value == "auto":
        return "Auto"
    if value == "manual":
        return "Manual"
    return "—"


def safe_next(target: str | None) -> str | None:
    """Allow only local absolute paths as post-login destinations."""
    if not target:
        return None
    target = target.strip()
    if (
        not target.startswith("/")
        or target.startswith("//")
        or "\\" in target
    ):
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


def _exam_is_locked(exam: dict) -> bool:
    return exam.get("status") == "closed" or int(
        exam.get("attempt_count") or 0
    ) > 0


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


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if getattr(g, "user", None) is None:
            flash("Please log in to continue.", "info")
            return _login_redirect()
        if g.user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)

    return wrapped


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
        DATABASE=os.path.join(app.instance_path, "online_examination.db"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config:
        app.config.update(test_config)

    database.init_app(app)

    app.jinja_env.filters["pretty_date"] = pretty_date
    app.jinja_env.filters["pretty_datetime"] = pretty_datetime
    app.jinja_env.filters["initials"] = initials
    app.jinja_env.filters["duration"] = duration_label
    app.jinja_env.filters["qty"] = qty
    app.jinja_env.filters["percentage"] = percentage_display
    app.jinja_env.filters["exam_status_class"] = exam_status_class
    app.jinja_env.filters["attempt_status_class"] = attempt_status_class
    app.jinja_env.filters["outcome_class"] = outcome_class
    app.jinja_env.filters["submission_label"] = submission_label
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
        if request.endpoint == "save_attempt":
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
                    next_url = safe_next(data["next"])
                    session.clear()
                    session[SESSION_USER_KEY] = user["id"]
                    session[CSRF_SESSION_KEY] = secrets.token_urlsafe(32)
                    flash(f"Welcome back, {user['full_name']}.", "success")
                    return redirect(next_url or url_for("dashboard"))
                errors["_form"] = "Invalid email address or password."
            flash("Please review the highlighted fields and try again.", "danger")
            return (
                render_template("login.html", data=data, errors=errors),
                400,
            )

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
                        role="student",
                    )
                except database.DuplicateRecordError as exc:
                    errors[exc.field or "email"] = str(exc)
                except database.BusinessRuleError as exc:
                    errors[exc.field or "_form"] = str(exc)
                else:
                    flash(
                        "Your student account was created. Please log in.",
                        "success",
                    )
                    return redirect(url_for("login"))
            flash("Please review the highlighted fields and try again.", "danger")
            return (
                render_template("register.html", data=data, errors=errors),
                400,
            )

        return render_template(
            "register.html", data=validators.blank_registration_form(), errors={}
        )

    @app.post("/logout")
    @login_required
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
        now = database.utc_now()
        if g.user["role"] == "admin":
            database.finalize_expired_attempts(now)
            stats = database.admin_dashboard_stats(now)
            recent = database.recent_attempts(limit=6)
            performance = database.exam_performance(limit=6)
            exams = database.list_exams(
                {"sort": "created", "order": "desc"}, page=1, per_page=5
            )[0]
            for exam in exams:
                exam["availability"] = exam_availability(exam, now)
                exam["is_locked"] = _exam_is_locked(exam)
            return render_template(
                "dashboard_admin.html",
                stats=stats,
                recent=recent,
                performance=performance,
                exams=exams,
                now=now,
            )

        database.finalize_expired_attempts(now, user_id=g.user["id"])
        stats = database.student_dashboard_stats(g.user["id"], now)
        recent = database.recent_attempts(limit=5, user_id=g.user["id"])
        exams = database.list_published_exams(
            g.user["id"], {"sort": "newest", "order": "desc"}, page=1, per_page=4
        )[0]
        decorate_exam_rows(exams, now)
        return render_template(
            "dashboard_student.html",
            stats=stats,
            recent=recent,
            exams=exams,
            now=now,
        )

    # ------------------------------------------------------------------
    # Student exams
    # ------------------------------------------------------------------

    @app.get("/exams")
    @login_required
    def student_exams():
        if g.user["role"] == "admin":
            return redirect(url_for("admin_exams"))
        now = database.utc_now()
        filters, page, per_page = validators.parse_student_exam_filters(
            request.args
        )
        rows, total = database.list_published_exams(
            g.user["id"], filters, page=page, per_page=per_page
        )
        decorate_exam_rows(rows, now)
        pagination = build_pagination("student_exams", page, per_page, total)
        return render_template(
            "student_exams.html",
            exams=rows,
            filters=filters,
            pagination=pagination,
            total=total,
            now=now,
        )

    @app.get("/exams/<int:exam_id>")
    @login_required
    def student_exam_detail(exam_id: int):
        if g.user["role"] == "admin":
            return redirect(url_for("admin_exam_detail", exam_id=exam_id))
        exam = database.get_exam(exam_id)
        if exam is None:
            abort(404)
        attempt = database.get_user_attempt(exam_id, g.user["id"])
        if exam["status"] != "published" and attempt is None:
            abort(404)
        now = database.utc_now()
        exam["availability"] = exam_availability(exam, now)
        can_start = (
            exam["status"] == "published"
            and exam["availability"]["code"] == "available"
            and attempt is None
            and int(exam.get("question_count") or 0) > 0
        )
        return render_template(
            "exam_detail.html",
            exam=exam,
            attempt=attempt,
            can_start=can_start,
            now=now,
        )

    @app.post("/exams/<int:exam_id>/start")
    @login_required
    def start_attempt(exam_id: int):
        if g.user["role"] != "student":
            abort(403)
        exam = database.get_exam(exam_id)
        if exam is None:
            abort(404)
        try:
            attempt_id, created = database.start_attempt(
                exam_id, g.user["id"]
            )
        except database.RecordNotFoundError:
            abort(404)
        except database.BusinessRuleError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("student_exam_detail", exam_id=exam_id))

        attempt = database.get_attempt(attempt_id)
        if attempt and attempt["status"] == "submitted":
            flash("This attempt has already been submitted.", "info")
            return redirect(url_for("result_detail", attempt_id=attempt_id))
        if created:
            flash(
                "Your examination has started. The timer is now running.",
                "success",
            )
        else:
            flash("Resuming your existing attempt.", "info")
        return redirect(url_for("take_attempt", attempt_id=attempt_id))

    @app.get("/attempts/<int:attempt_id>")
    @login_required
    def take_attempt(attempt_id: int):
        attempt = database.get_attempt(attempt_id)
        if attempt is None:
            abort(404)
        if g.user["role"] == "admin":
            abort(403)
        if int(attempt["user_id"]) != int(g.user["id"]):
            abort(404)
        if attempt["status"] == "submitted":
            return redirect(url_for("result_detail", attempt_id=attempt_id))

        now = database.utc_now()
        expires = database.parse_utc(attempt["expires_at"])
        if expires is not None and now >= expires:
            database.submit_attempt(
                attempt_id,
                user_id=g.user["id"],
                answers=None,
                now=now,
                auto=True,
            )
            flash(
                "Time expired. Your saved answers were submitted automatically.",
                "warning",
            )
            return redirect(url_for("result_detail", attempt_id=attempt_id))

        questions = database.list_questions_for_attempt(
            attempt_id, attempt["exam_id"]
        )
        if not questions:
            abort(404)
        remaining = max(0, int((expires - now).total_seconds()))
        answered = sum(1 for question in questions if question["selected_option"])
        return render_template(
            "exam_take.html",
            attempt=attempt,
            questions=questions,
            remaining_seconds=remaining,
            answered_count=answered,
            now=now,
        )

    @app.post("/attempts/<int:attempt_id>/save")
    @login_required
    def save_attempt(attempt_id: int):
        if not _csrf_is_valid():
            return jsonify({"ok": False, "error": "Invalid request token."}), 400
        if g.user["role"] == "admin":
            return jsonify({"ok": False, "error": "Not available."}), 403
        attempt = database.get_attempt(attempt_id)
        if attempt is None or int(attempt["user_id"]) != int(g.user["id"]):
            return jsonify({"ok": False, "error": "Attempt not found."}), 404
        if attempt["status"] == "submitted":
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "This attempt has already been submitted.",
                        "redirect": url_for(
                            "result_detail", attempt_id=attempt_id
                        ),
                    }
                ),
                409,
            )

        questions = database.list_questions_for_attempt(
            attempt_id, attempt["exam_id"]
        )
        answers, errors = validators.extract_attempt_answers(
            request.form, [question["id"] for question in questions]
        )
        if errors:
            return jsonify({"ok": False, "error": errors["_form"]}), 400
        try:
            result = database.save_attempt_answers(
                attempt_id, g.user["id"], answers
            )
        except database.RecordNotFoundError:
            return jsonify({"ok": False, "error": "Attempt not found."}), 404
        except database.BusinessRuleError as exc:
            if exc.field == "expired":
                database.submit_attempt(
                    attempt_id,
                    user_id=g.user["id"],
                    answers=None,
                    auto=True,
                )
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": str(exc),
                        "redirect": url_for(
                            "result_detail", attempt_id=attempt_id
                        ),
                    }
                ),
                409,
            )
        return jsonify(
            {
                "ok": True,
                "saved_at": database.format_local_datetime(
                    result["saved_at"]
                ),
            }
        )

    @app.post("/attempts/<int:attempt_id>/submit")
    @login_required
    def submit_attempt(attempt_id: int):
        attempt = database.get_attempt(attempt_id)
        if attempt is None:
            abort(404)
        if g.user["role"] == "admin":
            abort(403)
        if int(attempt["user_id"]) != int(g.user["id"]):
            abort(404)
        if attempt["status"] == "submitted":
            flash("This attempt has already been submitted.", "info")
            return redirect(url_for("result_detail", attempt_id=attempt_id))

        questions = database.list_questions_for_attempt(
            attempt_id, attempt["exam_id"]
        )
        answers, errors = validators.extract_attempt_answers(
            request.form, [question["id"] for question in questions]
        )
        if errors:
            flash(errors["_form"], "danger")
            abort(400)
        try:
            result = database.submit_attempt(
                attempt_id, user_id=g.user["id"], answers=answers
            )
        except database.RecordNotFoundError:
            abort(404)
        except database.BusinessRuleError as exc:
            flash(str(exc), "danger")
            abort(400)

        if result["auto"]:
            flash(
                "Your time had expired. Saved answers were submitted "
                "automatically.",
                "warning",
            )
        else:
            flash(
                f"Attempt submitted. You scored {result['score']} out of "
                f"{result['total_marks']}.",
                "success",
            )
        return redirect(url_for("result_detail", attempt_id=attempt_id))

    @app.get("/attempts/<int:attempt_id>/result")
    @login_required
    def result_detail(attempt_id: int):
        attempt = database.get_attempt(attempt_id)
        if attempt is None:
            abort(404)
        is_admin = g.user["role"] == "admin"
        if not is_admin and int(attempt["user_id"]) != int(g.user["id"]):
            abort(404)

        if attempt["status"] == "in_progress":
            now = database.utc_now()
            expires = database.parse_utc(attempt["expires_at"])
            if expires is not None and now >= expires:
                database.submit_attempt(
                    attempt_id,
                    user_id=attempt["user_id"],
                    answers=None,
                    now=now,
                    auto=True,
                )
                return redirect(url_for("result_detail", attempt_id=attempt_id))
            if is_admin:
                flash("This attempt is still in progress.", "info")
                return redirect(url_for("admin_results"))
            return redirect(url_for("take_attempt", attempt_id=attempt_id))

        rows = database.get_attempt_review_rows(attempt_id, attempt["exam_id"])
        correct_count = int(attempt["correct_count"])
        unanswered_count = sum(1 for row in rows if not row["selected_option"])
        incorrect_count = max(
            0,
            int(attempt["total_questions"]) - correct_count - unanswered_count,
        )
        return render_template(
            "result.html",
            attempt=attempt,
            rows=rows,
            is_admin=is_admin,
            time_taken=time_taken_label(attempt),
            correct_count=correct_count,
            incorrect_count=incorrect_count,
            unanswered_count=unanswered_count,
        )

    @app.get("/history")
    @login_required
    def student_history():
        if g.user["role"] == "admin":
            return redirect(url_for("admin_results"))
        now = database.utc_now()
        database.finalize_expired_attempts(now, user_id=g.user["id"])
        page, per_page = validators.parse_page_args(
            request.args, default_per_page=10
        )
        rows, total = database.get_user_attempts(
            g.user["id"], page=page, per_page=per_page
        )
        stats = database.get_user_attempt_stats(g.user["id"])
        pagination = build_pagination("student_history", page, per_page, total)
        return render_template(
            "student_history.html",
            attempts=rows,
            stats=stats,
            pagination=pagination,
            total=total,
        )

    # ------------------------------------------------------------------
    # Admin: examinations
    # ------------------------------------------------------------------

    @app.get("/admin/exams")
    @admin_required
    def admin_exams():
        now = database.utc_now()
        database.finalize_expired_attempts(now)
        filters, page, per_page = validators.parse_exam_filters(request.args)
        rows, total = database.list_exams(
            filters, page=page, per_page=per_page
        )
        decorate_exam_rows(rows, now)
        pagination = build_pagination("admin_exams", page, per_page, total)
        return render_template(
            "admin_exams.html",
            exams=rows,
            filters=filters,
            pagination=pagination,
            total=total,
            now=now,
        )

    @app.get("/admin/exams/<int:exam_id>")
    @admin_required
    def admin_exam_detail(exam_id: int):
        exam = database.get_exam(exam_id)
        if exam is None:
            abort(404)
        now = database.utc_now()
        exam["availability"] = exam_availability(exam, now)
        exam["is_locked"] = _exam_is_locked(exam)
        questions = database.list_questions(exam_id)
        attempts, _ = database.list_all_attempts(
            {"exam_id": exam_id}, page=1, per_page=5
        )
        return render_template(
            "admin_exam_detail.html",
            exam=exam,
            questions=questions,
            attempts=attempts,
            now=now,
        )

    @app.route("/admin/exams/add", methods=["GET", "POST"])
    @admin_required
    def admin_exam_add():
        if request.method == "POST":
            data = validators.extract_exam_form(request.form)
            errors = validators.validate_exam(data)
            if not errors:
                try:
                    exam_id = database.create_exam(
                        validators.exam_payload(data), g.user["id"]
                    )
                except database.BusinessRuleError as exc:
                    errors[exc.field or "_form"] = str(exc)
                else:
                    flash(
                        "Examination created as a draft. Add questions, then "
                        "publish it.",
                        "success",
                    )
                    return redirect(
                        url_for("admin_exam_detail", exam_id=exam_id)
                    )
            flash("Please review the highlighted fields and try again.", "danger")
            return (
                render_template(
                    "exam_form.html",
                    data=data,
                    errors=errors,
                    mode="add",
                    exam=None,
                ),
                400,
            )

        return render_template(
            "exam_form.html",
            data=validators.blank_exam_form(),
            errors={},
            mode="add",
            exam=None,
        )

    @app.route("/admin/exams/<int:exam_id>/edit", methods=["GET", "POST"])
    @admin_required
    def admin_exam_edit(exam_id: int):
        exam = database.get_exam(exam_id)
        if exam is None:
            abort(404)
        if _exam_is_locked(exam):
            flash(
                "This examination is locked because it is closed or at least "
                "one student has started it.",
                "danger",
            )
            return redirect(url_for("admin_exam_detail", exam_id=exam_id))

        if request.method == "POST":
            data = validators.extract_exam_form(request.form)
            errors = validators.validate_exam(data)
            if not errors:
                try:
                    database.update_exam(
                        exam_id, validators.exam_payload(data)
                    )
                except database.BusinessRuleError as exc:
                    errors[exc.field or "_form"] = str(exc)
                else:
                    flash("Examination details updated.", "success")
                    return redirect(
                        url_for("admin_exam_detail", exam_id=exam_id)
                    )
            flash("Please review the highlighted fields and try again.", "danger")
            return (
                render_template(
                    "exam_form.html",
                    data=data,
                    errors=errors,
                    mode="edit",
                    exam=exam,
                ),
                400,
            )

        return render_template(
            "exam_form.html",
            data=validators.exam_form_values(exam),
            errors={},
            mode="edit",
            exam=exam,
        )

    @app.post("/admin/exams/<int:exam_id>/publish")
    @admin_required
    def admin_exam_publish(exam_id: int):
        try:
            database.publish_exam(exam_id)
        except database.RecordNotFoundError:
            abort(404)
        except database.BusinessRuleError as exc:
            flash(str(exc), "danger")
        else:
            flash("Examination published. Students can now see it.", "success")
        return redirect(url_for("admin_exam_detail", exam_id=exam_id))

    @app.post("/admin/exams/<int:exam_id>/close")
    @admin_required
    def admin_exam_close(exam_id: int):
        try:
            database.close_exam(exam_id)
        except database.RecordNotFoundError:
            abort(404)
        except database.BusinessRuleError as exc:
            flash(str(exc), "danger")
        else:
            flash("Examination closed. Existing results are preserved.", "success")
        return redirect(url_for("admin_exam_detail", exam_id=exam_id))

    @app.post("/admin/exams/<int:exam_id>/delete")
    @admin_required
    def admin_exam_delete(exam_id: int):
        try:
            database.delete_exam(exam_id)
        except database.RecordNotFoundError:
            abort(404)
        except database.BusinessRuleError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("admin_exam_detail", exam_id=exam_id))
        flash("Examination and its questions were deleted.", "success")
        return redirect(url_for("admin_exams"))

    # ------------------------------------------------------------------
    # Admin: questions
    # ------------------------------------------------------------------

    @app.get("/admin/exams/<int:exam_id>/questions")
    @admin_required
    def admin_questions(exam_id: int):
        exam = database.get_exam(exam_id)
        if exam is None:
            abort(404)
        exam["is_locked"] = _exam_is_locked(exam)
        questions = database.list_questions(exam_id)
        return render_template(
            "admin_questions.html",
            exam=exam,
            questions=questions,
        )

    @app.route(
        "/admin/exams/<int:exam_id>/questions/add", methods=["GET", "POST"]
    )
    @admin_required
    def admin_question_add(exam_id: int):
        exam = database.get_exam(exam_id)
        if exam is None:
            abort(404)
        if _exam_is_locked(exam):
            flash(
                "Questions cannot be changed because the examination is "
                "locked.",
                "danger",
            )
            return redirect(url_for("admin_exam_detail", exam_id=exam_id))

        if request.method == "POST":
            data = validators.extract_question_form(request.form)
            errors = validators.validate_question(data)
            if not errors:
                try:
                    database.create_question(
                        exam_id, validators.question_payload(data)
                    )
                except database.BusinessRuleError as exc:
                    errors[exc.field or "_form"] = str(exc)
                except database.DuplicateRecordError as exc:
                    errors[exc.field or "position"] = str(exc)
                else:
                    flash("Question added.", "success")
                    return redirect(
                        url_for("admin_questions", exam_id=exam_id)
                    )
            flash("Please review the highlighted fields and try again.", "danger")
            return (
                render_template(
                    "question_form.html",
                    exam=exam,
                    data=data,
                    errors=errors,
                    mode="add",
                    question=None,
                ),
                400,
            )

        return render_template(
            "question_form.html",
            exam=exam,
            data=validators.blank_question_form(),
            errors={},
            mode="add",
            question=None,
        )

    @app.route(
        "/admin/exams/<int:exam_id>/questions/<int:question_id>/edit",
        methods=["GET", "POST"],
    )
    @admin_required
    def admin_question_edit(exam_id: int, question_id: int):
        exam = database.get_exam(exam_id)
        if exam is None:
            abort(404)
        question = database.get_question(question_id, exam_id)
        if question is None:
            abort(404)
        if _exam_is_locked(exam):
            flash(
                "Questions cannot be changed because the examination is "
                "locked.",
                "danger",
            )
            return redirect(url_for("admin_exam_detail", exam_id=exam_id))

        if request.method == "POST":
            data = validators.extract_question_form(request.form)
            errors = validators.validate_question(data)
            if not errors:
                payload = validators.question_payload(data)
                if payload["position"] < 1:
                    payload["position"] = int(question["position"])
                try:
                    database.update_question(question_id, exam_id, payload)
                except database.BusinessRuleError as exc:
                    errors[exc.field or "_form"] = str(exc)
                except database.DuplicateRecordError as exc:
                    errors[exc.field or "position"] = str(exc)
                else:
                    flash("Question updated.", "success")
                    return redirect(
                        url_for("admin_questions", exam_id=exam_id)
                    )
            flash("Please review the highlighted fields and try again.", "danger")
            return (
                render_template(
                    "question_form.html",
                    exam=exam,
                    data=data,
                    errors=errors,
                    mode="edit",
                    question=question,
                ),
                400,
            )

        return render_template(
            "question_form.html",
            exam=exam,
            data=validators.question_form_values(question),
            errors={},
            mode="edit",
            question=question,
        )

    @app.post(
        "/admin/exams/<int:exam_id>/questions/<int:question_id>/delete"
    )
    @admin_required
    def admin_question_delete(exam_id: int, question_id: int):
        exam = database.get_exam(exam_id)
        if exam is None:
            abort(404)
        try:
            database.delete_question(question_id, exam_id)
        except database.RecordNotFoundError:
            abort(404)
        except database.BusinessRuleError as exc:
            flash(str(exc), "danger")
        else:
            flash("Question deleted.", "success")
        return redirect(url_for("admin_questions", exam_id=exam_id))

    # ------------------------------------------------------------------
    # Admin: results and CSV
    # ------------------------------------------------------------------

    @app.get("/admin/results")
    @admin_required
    def admin_results():
        now = database.utc_now()
        database.finalize_expired_attempts(now)
        filters, errors = validators.parse_result_filters(request.args)
        page = int(filters.get("page") or 1)
        per_page = int(filters.get("per_page") or 15)
        rows, total = database.list_all_attempts(
            filters, page=page, per_page=per_page
        )
        summary = database.attempt_summary(filters)
        performance = database.exam_performance(limit=10)
        exams = database.list_exam_options()
        pagination = build_pagination("admin_results", page, per_page, total)
        if errors:
            flash("Please review the highlighted filters and try again.", "danger")
        response = render_template(
            "admin_results.html",
            attempts=rows,
            filters=filters,
            errors=errors,
            summary=summary,
            performance=performance,
            exams=exams,
            pagination=pagination,
            total=total,
            now=now,
        )
        if errors:
            return response, 400
        return response

    @app.get("/admin/results/export.csv")
    @admin_required
    def admin_export_results():
        filters, errors = validators.parse_result_filters(request.args)
        if errors:
            flash("Please review the highlighted filters and try again.", "danger")
            abort(400)
        rows = database.export_attempt_rows(filters)
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(
            [
                "Attempt",
                "Student",
                "Email",
                "Exam",
                "Status",
                "Submission Type",
                "Score",
                "Total",
                "Percentage",
                "Outcome",
                "Started",
                "Submitted",
            ]
        )
        for row in rows:
            submitted = row.get("status") == "submitted"
            writer.writerow(
                [
                    row["id"],
                    csv_safe(row.get("student_name")),
                    csv_safe(row.get("student_email")),
                    csv_safe(row.get("exam_title")),
                    "Submitted" if submitted else "In progress",
                    submission_label(row.get("submission_type")),
                    row.get("score") if submitted else "",
                    row.get("total_marks") if submitted else "",
                    (
                        percentage_display(row.get("percentage"))
                        if submitted
                        else ""
                    ),
                    result_label(row),
                    database.format_local_datetime(row.get("started_at")),
                    database.format_local_datetime(row.get("submitted_at")),
                ]
            )
        filename = f"exam_results_{date.today():%Y%m%d}.csv"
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

    @app.errorhandler(403)
    def forbidden(error):
        return (
            render_template(
                "error.html",
                code=403,
                title="Access denied",
                message="You do not have permission to access this page.",
            ),
            403,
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
        if request.endpoint == "save_attempt":
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "An unexpected error occurred. Please try again.",
                    }
                ),
                500,
            )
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
