"""Shared pytest fixtures for the Online Examination System.

Every test receives a brand-new SQLite file in pytest's temporary directory,
so the real instance database is never touched.
"""

from __future__ import annotations

import csv
import io
import secrets
import sys
from datetime import timedelta
from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import database  # noqa: E402
from app import CSRF_SESSION_KEY, create_app  # noqa: E402

ADMIN_PASSWORD = "Admin@12345"
STUDENT_PASSWORD = "Student@12345"
DEFAULT_PASSWORD = "Student@12345"

_HASH_CACHE: dict[str, str] = {}


def hash_for(password: str) -> str:
    """Cache hashes by password so fixtures stay fast; real registration
    and login tests still exercise the actual hashing functions."""
    if password not in _HASH_CACHE:
        _HASH_CACHE[password] = generate_password_hash(password)
    return _HASH_CACHE[password]


@pytest.fixture()
def app(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret-key",
            "DATABASE": str(tmp_path / "test_exams.db"),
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
def csrf_token(client):
    """Seed a known CSRF token in the test client's signed session."""
    token = secrets.token_urlsafe(32)
    with client.session_transaction() as session:
        session[CSRF_SESSION_KEY] = token
    return token


@pytest.fixture()
def submit(client):
    """POST helper that reads the *current* session CSRF token.

    Login and logout rotate the token, so reading it at call time is safer
    than capturing the fixture value once.
    """

    def _submit(url: str, data: dict | None = None, **kwargs):
        with client.session_transaction() as session:
            token = session.get(CSRF_SESSION_KEY)
            if not token:
                token = secrets.token_urlsafe(32)
                session[CSRF_SESSION_KEY] = token
        payload = dict(data or {})
        payload.setdefault("csrf_token", token)
        return client.post(url, data=payload, **kwargs)

    return _submit


@pytest.fixture()
def login(submit):
    def _login(email: str, password: str, **kwargs):
        return submit(
            "/login", {"email": email, "password": password}, **kwargs
        )

    return _login


@pytest.fixture()
def make_user(app_ctx):
    counter = {"value": 0}

    def _make(
        role: str = "student",
        full_name: str | None = None,
        email: str | None = None,
        password: str | None = None,
    ) -> int:
        counter["value"] += 1
        full_name = full_name or f"Test User {counter['value']}"
        email = email or f"user{counter['value']}@example.com"
        password = password or DEFAULT_PASSWORD
        return database.create_user(
            full_name, email, hash_for(password), role=role
        )

    return _make


@pytest.fixture()
def admin(app_ctx, make_user):
    user_id = make_user(
        role="admin",
        full_name="Test Administrator",
        email="admin@example.com",
        password=ADMIN_PASSWORD,
    )
    user = database.get_user_by_id(user_id)
    return {**user, "id": user_id, "password": ADMIN_PASSWORD}


@pytest.fixture()
def student(app_ctx, make_user):
    user_id = make_user(
        role="student",
        full_name="Test Student",
        email="student@example.com",
        password=STUDENT_PASSWORD,
    )
    user = database.get_user_by_id(user_id)
    return {**user, "id": user_id, "password": STUDENT_PASSWORD}


@pytest.fixture()
def another_student(app_ctx, make_user):
    user_id = make_user(
        role="student",
        full_name="Another Student",
        email="another@example.com",
        password=STUDENT_PASSWORD,
    )
    user = database.get_user_by_id(user_id)
    return {**user, "id": user_id, "password": STUDENT_PASSWORD}


@pytest.fixture()
def login_admin(login, admin):
    def _login(**kwargs):
        return login(admin["email"], admin["password"], **kwargs)

    return _login


@pytest.fixture()
def login_student(login, student):
    def _login(**kwargs):
        return login(student["email"], student["password"], **kwargs)

    return _login


@pytest.fixture()
def make_exam(app_ctx, admin):
    counter = {"value": 0}

    def _make(
        status: str = "draft",
        questions: int = 2,
        pass_mark: int = 50,
        duration: int = 20,
        available_from: str | None = None,
        available_until: str | None = None,
        created_at: str | None = None,
        publish_now=None,
        marks: int = 2,
    ) -> int:
        counter["value"] += 1
        exam_id = database.create_exam(
            {
                "title": f"Test Examination {counter['value']}",
                "description": "A test examination.",
                "duration_minutes": duration,
                "pass_mark_percent": pass_mark,
                "available_from": available_from,
                "available_until": available_until,
            },
            admin["id"],
            created_at=created_at,
        )
        for index in range(questions):
            correct = "A" if index % 2 == 0 else "B"
            database.create_question(
                exam_id,
                {
                    "question_text": f"Question {index + 1} for test examination?",
                    "option_a": f"Option A{index + 1}",
                    "option_b": f"Option B{index + 1}",
                    "option_c": f"Option C{index + 1}",
                    "option_d": f"Option D{index + 1}",
                    "correct_option": correct,
                    "marks": marks,
                    "position": index + 1,
                },
            )
        if status in {"published", "closed"}:
            database.publish_exam(exam_id, now=publish_now)
        if status == "closed":
            database.close_exam(exam_id, now=publish_now)
        return exam_id

    return _make


@pytest.fixture()
def published_exam(make_exam):
    return make_exam(status="published", questions=2)


@pytest.fixture()
def exam(published_exam):
    return published_exam


@pytest.fixture()
def draft_exam(make_exam):
    return make_exam(status="draft", questions=2)


@pytest.fixture()
def make_attempt(app_ctx):
    def _make(exam_id: int, user_id: int, now=None) -> int:
        attempt_id, _created = database.start_attempt(
            exam_id, user_id, now=now
        )
        return attempt_id

    return _make


@pytest.fixture()
def attempt(published_exam, student, make_attempt):
    return make_attempt(published_exam, student["id"])


@pytest.fixture()
def make_submitted_attempt(app_ctx):
    def _make(
        exam_id: int,
        user_id: int,
        answers: dict[int, str] | None = None,
        now=None,
        all_correct: bool = True,
    ) -> int:
        attempt_id, _created = database.start_attempt(
            exam_id, user_id, now=now
        )
        questions = database.list_questions(exam_id)
        if answers is None:
            if all_correct:
                answers = {
                    int(question["id"]): question["correct_option"]
                    for question in questions
                }
            else:
                answers = {}
        database.save_attempt_answers(
            attempt_id, user_id, answers, now=now
        )
        database.submit_attempt(
            attempt_id, user_id, answers=answers, now=now
        )
        return attempt_id

    return _make


@pytest.fixture()
def submitted_attempt(published_exam, student, make_submitted_attempt):
    return make_submitted_attempt(published_exam, student["id"])


class Clock:
    def __init__(self, now):
        self.now = now

    def advance(self, seconds: int = 0, minutes: int = 0, days: int = 0):
        self.now = self.now + timedelta(
            seconds=seconds, minutes=minutes, days=days
        )
        return self.now


@pytest.fixture()
def clock(monkeypatch):
    current = Clock(database.utc_now())
    monkeypatch.setattr(database, "utc_now", lambda: current.now)
    return current


@pytest.fixture()
def query_count(db):
    def _run(callable_) -> list[str]:
        statements: list[str] = []
        db.set_trace_callback(statements.append)
        try:
            callable_()
        finally:
            db.set_trace_callback(None)
        return statements

    return _run


@pytest.fixture()
def csv_rows():
    def _rows(response) -> list[list[str]]:
        text = response.get_data(as_text=True).lstrip("﻿")
        return list(csv.reader(io.StringIO(text)))

    return _rows


@pytest.fixture()
def exam_form():
    def _form(**overrides) -> dict[str, str]:
        data = {
            "title": "New Test Examination",
            "description": "An examination created in a test.",
            "duration_minutes": "30",
            "pass_mark_percent": "50",
            "available_from": "",
            "available_until": "",
        }
        data.update({key: str(value) for key, value in overrides.items()})
        return data

    return _form


@pytest.fixture()
def question_form():
    def _form(**overrides) -> dict[str, str]:
        data = {
            "question_text": "Which option is correct in this test question?",
            "option_a": "First option",
            "option_b": "Second option",
            "option_c": "Third option",
            "option_d": "Fourth option",
            "correct_option": "A",
            "marks": "2",
            "position": "",
        }
        data.update({key: str(value) for key, value in overrides.items()})
        return data

    return _form


@pytest.fixture()
def registration_form():
    def _form(**overrides) -> dict[str, str]:
        data = {
            "full_name": "New Student",
            "email": "new.student@example.com",
            "password": "NewStudent123",
            "confirm_password": "NewStudent123",
        }
        data.update({key: str(value) for key, value in overrides.items()})
        return data

    return _form


@pytest.fixture()
def answers_for(app_ctx):
    def _answers(exam_id: int, correct: int | None = None) -> dict[int, str]:
        questions = database.list_questions(exam_id)
        answers = {}
        for index, question in enumerate(questions):
            if correct is None or index < correct:
                answers[int(question["id"])] = question["correct_option"]
            else:
                wrong = next(
                    letter
                    for letter in database.OPTION_LETTERS
                    if letter != question["correct_option"]
                )
                answers[int(question["id"])] = wrong
        return answers

    return _answers


@pytest.fixture()
def attempt_form():
    def _form(answers: dict[int, str]) -> dict[str, str]:
        return {
            f"answer_{question_id}": value
            for question_id, value in answers.items()
        }

    return _form
