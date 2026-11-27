import sqlite3

import pytest

import database


def _employee_data(department_id: int, **overrides) -> dict:
    data = {
        "first_name": "Nimal",
        "last_name": "Perera",
        "email": "nimal.perera@example.com",
        "phone": "+94 71 234 5678",
        "gender": "Male",
        "date_of_birth": "1990-05-14",
        "address": "12 Galle Road, Colombo 03",
        "department_id": department_id,
        "job_title": "Software Engineer",
        "employment_type": "Full-Time",
        "hire_date": "2024-01-15",
        "employment_status": "Active",
        "emergency_contact": "Sunil Perera (Father)",
        "emergency_phone": "+94 77 765 4321",
        "notes": "Test employee",
    }
    data.update(overrides)
    return data


def test_schema_initialises_and_foreign_keys_are_enabled(app_ctx, db):
    assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    tables = {
        row["name"]
        for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    assert {"departments", "employees"} <= tables

    database.init_db()
    assert db.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == 0


def test_department_crud_and_counts(make_department, make_employee):
    department = make_department(
        department_code="HR",
        department_name="Human Resources",
        description="People team.",
    )
    fetched = database.get_department(department)
    assert fetched["department_code"] == "HR"
    assert fetched["employee_count"] == 0

    database.update_department(department, "HR", "People and Culture", "Updated")
    assert database.get_department(department)["department_name"] == "People and Culture"

    make_employee(department_id=department)
    rows = database.list_departments("People")
    assert len(rows) == 1
    assert rows[0]["employee_count"] == 1
    assert rows[0]["active_count"] == 1

    with pytest.raises(database.BusinessRuleError):
        database.delete_department(department)
    assert database.get_department(department) is not None


def test_duplicate_department_code_and_name_are_case_insensitive(make_department):
    make_department(department_code="ENG", department_name="Engineering")

    with pytest.raises(database.DuplicateRecordError) as code_error:
        make_department(department_code="eng", department_name="Another Team")
    assert code_error.value.field == "department_code"

    with pytest.raises(database.DuplicateRecordError) as name_error:
        make_department(department_code="ENG2", department_name="engineering")
    assert name_error.value.field == "department_name"


def test_employee_codes_are_sequential_and_never_reused(
    make_employee, fetchone
):
    first = make_employee(email="first@example.com")
    second = make_employee(email="second@example.com")

    assert database.get_employee(first)["employee_code"] == "EMP-0001"
    assert database.get_employee(second)["employee_code"] == "EMP-0002"

    database.delete_employee(second)
    third = make_employee(email="third@example.com")
    assert database.get_employee(third)["employee_code"] == "EMP-0003"
    assert fetchone("SELECT COUNT(*) AS count FROM employees")["count"] == 2


def test_employee_code_format_supports_five_digits():
    assert database.format_employee_code(1) == "EMP-0001"
    assert database.format_employee_code(9999) == "EMP-9999"
    assert database.format_employee_code(10000) == "EMP-10000"


def test_reset_database_restarts_employee_codes(app_ctx, make_department, make_employee):
    first = make_employee()
    assert database.get_employee(first)["employee_code"] == "EMP-0001"

    database.reset_database()
    assert database.dashboard_stats()["total_employees"] == 0
    assert database.dashboard_stats()["total_departments"] == 0

    new_department = database.create_department("ENG", "Engineering")
    new_employee = make_employee(
        department_id=new_department, email="after-reset@example.com"
    )
    assert database.get_employee(new_employee)["employee_code"] == "EMP-0001"


def test_duplicate_email_is_rejected_case_insensitively(make_employee):
    make_employee(email="Same.Person@Example.com")
    with pytest.raises(database.DuplicateRecordError) as error:
        make_employee(email="same.person@example.com")
    assert error.value.field == "email"


def test_update_employee_allows_own_email_and_rejects_another_email(
    make_employee, employee_row_payload
):
    first = make_employee(email="first@example.com")
    second = make_employee(email="second@example.com")

    first_row = database.get_employee(first)
    payload = employee_row_payload(first_row)
    database.update_employee(first, payload)
    assert database.get_employee(first)["email"] == "first@example.com"

    payload["email"] = "SECOND@example.com"
    with pytest.raises(database.DuplicateRecordError):
        database.update_employee(first, payload)
    assert database.get_employee(first)["email"] == "first@example.com"
    assert database.get_employee(second)["email"] == "second@example.com"


def test_foreign_key_rejects_unknown_department(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            """
            INSERT INTO employees (
                employee_code, first_name, last_name, email, phone, address,
                department_id, job_title, employment_type, hire_date,
                employment_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "EMP-TEST",
                "Test",
                "User",
                "test@example.com",
                "0712345678",
                "Address",
                999,
                "Engineer",
                "Full-Time",
                "2024-01-15",
                "Active",
            ),
        )


def test_database_check_constraints_reject_invalid_enum_values(make_employee):
    with pytest.raises(sqlite3.IntegrityError):
        make_employee(employment_status="Retired")

    with pytest.raises(sqlite3.IntegrityError):
        make_employee(employment_type="Freelance")


def test_database_rejects_date_of_birth_after_hire_date(make_employee):
    with pytest.raises(sqlite3.IntegrityError):
        make_employee(date_of_birth="2025-01-01", hire_date="2024-01-01")


def test_delete_department_blocked_while_employees_assigned(
    make_department, make_employee
):
    department = make_department()
    employee = make_employee(department_id=department)

    with pytest.raises(database.BusinessRuleError) as error:
        database.delete_department(department)
    assert "employee" in str(error.value).lower()
    assert database.get_department(department) is not None
    assert database.get_employee(employee) is not None

    database.delete_employee(employee)
    database.delete_department(department)
    assert database.get_department(department) is None


def test_missing_records_raise_not_found(app_ctx):
    with pytest.raises(database.RecordNotFoundError):
        database.delete_employee(999)
    with pytest.raises(database.RecordNotFoundError):
        database.delete_department(999)


def test_transaction_rolls_back_on_exception(app_ctx, db, fetchone):
    with pytest.raises(RuntimeError):
        with database.transaction() as connection:
            connection.execute(
                "INSERT INTO departments (department_code, department_name) VALUES (?, ?)",
                ("TMP", "Temporary Department"),
            )
            raise RuntimeError("forced failure")

    assert fetchone(
        "SELECT COUNT(*) AS count FROM departments WHERE department_code = 'TMP'"
    )["count"] == 0


def test_database_persists_across_app_instances(tmp_path):
    from app import create_app

    database_path = str(tmp_path / "persistent.db")
    first_app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test",
            "DATABASE": database_path,
        }
    )
    with first_app.app_context():
        department = database.create_department("ENG", "Engineering")
        employee = database.create_employee(_employee_data(department))

    second_app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test",
            "DATABASE": database_path,
        }
    )
    with second_app.app_context():
        saved = database.get_employee(employee)
        assert saved is not None
        assert saved["email"] == "nimal.perera@example.com"
        assert database.get_department(department)["department_code"] == "ENG"


def test_employee_list_pagination_and_total(make_employee):
    for index in range(20):
        make_employee(
            first_name=f"Person{index:02d}",
            last_name="Pagination",
            email=f"page{index:02d}@example.com",
        )

    rows, total = database.list_employees({}, page=1, per_page=10)
    assert total == 20
    assert len(rows) == 10

    rows, total = database.list_employees({}, page=3, per_page=10)
    assert total == 20
    assert len(rows) == 10

    rows, total = database.list_employees({}, page=99, per_page=10)
    assert total == 20
    assert len(rows) == 10
    assert rows[-1]["employee_code"] == "EMP-0020"


def test_list_employee_query_count_is_constant(app_ctx, db, make_employee):
    for index in range(5):
        make_employee(email=f"count{index}@example.com")

    statements: list[str] = []
    db.set_trace_callback(statements.append)
    try:
        database.list_employees({}, page=1, per_page=10)
    finally:
        db.set_trace_callback(None)

    selects = [
        statement
        for statement in statements
        if statement.lstrip().upper().startswith("SELECT")
    ]
    assert len(selects) == 2  # COUNT + page query, regardless of row count


def test_dashboard_and_report_query_counts(app_ctx, db, make_employee, make_department):
    make_employee()

    def count_selects(callable_):
        statements: list[str] = []
        db.set_trace_callback(statements.append)
        try:
            callable_()
        finally:
            db.set_trace_callback(None)
        return len(
            [
                statement
                for statement in statements
                if statement.lstrip().upper().startswith("SELECT")
            ]
        )

    assert count_selects(database.dashboard_stats) == 1
    assert count_selects(database.department_distribution) == 1
    assert count_selects(database.recent_hires) == 1
    assert count_selects(lambda: database.report_employee_rows({})) == 1
    assert count_selects(lambda: database.report_department_rows({})) == 1
    assert count_selects(lambda: database.report_employment_type_rows({})) == 1
    assert count_selects(lambda: database.report_recently_joined_rows({})) == 1


def test_indexes_and_query_plans_use_filter_indexes(app_ctx, db):
    index_names = {
        row["name"] for row in db.execute("PRAGMA index_list('employees')")
    }
    assert {
        "idx_employees_email_unique",
        "idx_employees_department",
        "idx_employees_status",
        "idx_employees_type",
        "idx_employees_hire_date",
        "idx_employees_name",
        "idx_employees_department_status",
    } <= index_names

    status_plan = " ".join(
        str(dict(row)["detail"])
        for row in db.execute(
            "EXPLAIN QUERY PLAN SELECT * FROM employees WHERE employment_status = ?",
            ("Active",),
        )
    )
    assert "idx_employees_status" in status_plan

    department_plan = " ".join(
        str(dict(row)["detail"])
        for row in db.execute(
            "EXPLAIN QUERY PLAN SELECT * FROM employees WHERE department_id = ?",
            (1,),
        )
    )
    assert (
        "idx_employees_department" in department_plan
        or "idx_employees_department_status" in department_plan
    )


def test_seed_demo_data_is_idempotent(app_ctx):
    from seed_demo import seed_demo_data

    first = seed_demo_data()
    assert first["departments_added"] == 6
    assert first["employees_added"] == 60

    second = seed_demo_data()
    assert second["departments_added"] == 0
    assert second["employees_added"] == 0
    assert second["employees_skipped"] == 60

    assert database.dashboard_stats()["total_employees"] == 60
    assert database.dashboard_stats()["total_departments"] == 6
