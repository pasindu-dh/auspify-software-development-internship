import csv
import io
from datetime import date, timedelta

import pytest

from app import REPORT_TYPES, build_report


@pytest.fixture()
def report_employees(make_employee, department_id, make_department):
    human_resources = make_department(
        department_code="HR",
        department_name="Human Resources",
        description="People team.",
    )
    today = date.today()
    alice = make_employee(
        department_id=department_id,
        first_name="Alice",
        last_name="Zephyr",
        email="alice@example.com",
        phone="+94 71 111 2222",
        job_title="Senior Engineer",
        employment_status="Active",
        employment_type="Full-Time",
        hire_date=(today - timedelta(days=5)).isoformat(),
    )
    bob = make_employee(
        department_id=department_id,
        first_name="Bob",
        last_name="Yilmaz",
        email="bob@example.com",
        phone="+94 77 333 4444",
        job_title="Engineer",
        employment_status="On Leave",
        employment_type="Contract",
        hire_date=(today - timedelta(days=100)).isoformat(),
    )
    carol = make_employee(
        department_id=human_resources,
        first_name="Carol",
        last_name="Xavier",
        email="carol@example.com",
        phone="+94 76 555 6666",
        job_title="HR Manager",
        employment_status="Inactive",
        employment_type="Part-Time",
        hire_date=(today - timedelta(days=40)).isoformat(),
    )
    dave = make_employee(
        department_id=human_resources,
        first_name="Dave",
        last_name="Wilson",
        email="dave@example.com",
        phone="+94 75 777 8888",
        job_title="Finance Analyst",
        employment_status="Active",
        employment_type="Full-Time",
        hire_date=(today - timedelta(days=400)).isoformat(),
    )
    return {
        "engineering": department_id,
        "human_resources": human_resources,
        "alice": alice,
        "bob": bob,
        "carol": carol,
        "dave": dave,
    }


def _report_page(client, key, **params):
    params["report"] = key
    return client.get("/reports", query_string=params)


def _csv_rows(client, key, **params):
    params["report"] = key
    response = client.get("/reports/export", query_string=params)
    body = response.get_data(as_text=True)
    reader = csv.reader(io.StringIO(body.lstrip("﻿")))
    return response, list(reader)


def test_all_report_types_render(client, report_employees):
    for key, meta in REPORT_TYPES.items():
        response = _report_page(client, key)
        assert response.status_code == 200, key
        assert meta["title"] in response.get_data(as_text=True)


def test_status_specific_reports_filter_rows(client, report_employees):
    active = _report_page(client, "active").get_data(as_text=True)
    assert "Alice Zephyr" in active
    assert "Dave Wilson" in active
    assert "Bob Yilmaz" not in active
    assert "Carol Xavier" not in active

    inactive = _report_page(client, "inactive").get_data(as_text=True)
    assert "Carol Xavier" in inactive
    assert "Alice Zephyr" not in inactive

    on_leave = _report_page(client, "on_leave").get_data(as_text=True)
    assert "Bob Yilmaz" in on_leave
    assert "Carol Xavier" not in on_leave


def test_department_report_groups_rows(client, report_employees):
    response = _report_page(client, "department")
    text = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Department-wise Employee Report" in text

    export, rows = _csv_rows(client, "department")
    assert export.status_code == 200
    assert rows[0] == ["Code", "Department", "Employees", "Active", "Inactive", "On Leave"]
    data = {row[1]: row for row in rows[1:]}
    assert data["Engineering"][2:] == ["2", "1", "0", "1"]
    assert data["Human Resources"][2:] == ["2", "1", "1", "0"]


def test_employment_type_report_groups_rows(client, report_employees):
    export, rows = _csv_rows(client, "employment_type")
    assert export.status_code == 200
    assert rows[0] == [
        "Employment Type",
        "Employees",
        "Active",
        "Inactive",
        "On Leave",
    ]
    assert len(rows[1:]) == 3
    counts = {row[0]: row[1] for row in rows[1:]}
    assert counts == {"Full-Time": "2", "Part-Time": "1", "Contract": "1"}


def test_recently_joined_default_window_and_override(client, report_employees):
    default = _report_page(client, "recently_joined").get_data(as_text=True)
    assert "Alice Zephyr" in default
    assert "Bob Yilmaz" not in default
    assert "Carol Xavier" not in default
    assert "Dave Wilson" not in default

    today = date.today()
    override = _report_page(
        client,
        "recently_joined",
        hire_from=(today - timedelta(days=500)).isoformat(),
        hire_to=today.isoformat(),
    ).get_data(as_text=True)
    for name in ("Alice Zephyr", "Bob Yilmaz", "Carol Xavier", "Dave Wilson"):
        assert name in override


def test_report_filters_apply(client, report_employees):
    department = _report_page(
        client, "complete", department=report_employees["human_resources"]
    ).get_data(as_text=True)
    assert "Carol Xavier" in department
    assert "Dave Wilson" in department
    assert "Alice Zephyr" not in department

    active = _report_page(client, "complete", status="Active").get_data(as_text=True)
    assert "Alice Zephyr" in active
    assert "Dave Wilson" in active
    assert "Bob Yilmaz" not in active

    contract = _report_page(client, "complete", type="Contract").get_data(as_text=True)
    assert "Bob Yilmaz" in contract
    assert "Alice Zephyr" not in contract

    search = _report_page(client, "complete", q="Alice").get_data(as_text=True)
    assert "Alice Zephyr" in search
    assert "Bob Yilmaz" not in search


def test_report_date_range_filter(client, report_employees):
    today = date.today()
    response = _report_page(
        client,
        "complete",
        hire_from=(today - timedelta(days=150)).isoformat(),
        hire_to=today.isoformat(),
    )
    text = response.get_data(as_text=True)
    assert "Alice Zephyr" in text
    assert "Bob Yilmaz" in text
    assert "Carol Xavier" in text
    assert "Dave Wilson" not in text


def test_summary_is_derived_from_the_same_rows(app_ctx, report_employees):
    report = build_report("complete", {})
    summary = {item["label"]: item["value"] for item in report["summary"]}
    assert summary == {
        "Employees": 4,
        "Active": 2,
        "Inactive": 1,
        "On Leave": 1,
        "Departments": 2,
    }
    assert len(report["rows"]) == 4

    department_report = build_report("department", {})
    department_summary = {
        item["label"]: item["value"] for item in department_report["summary"]
    }
    assert department_summary["Employees"] == 4
    assert department_summary["Departments"] == 2

    type_report = build_report("employment_type", {})
    type_summary = {
        item["label"]: item["value"] for item in type_report["summary"]
    }
    assert type_summary["Employees"] == 4
    assert type_summary["Types"] == 3


def test_status_specific_summary_is_consistent(app_ctx, report_employees):
    active_report = build_report("active", {})
    summary = {item["label"]: item["value"] for item in active_report["summary"]}
    assert summary["Employees"] == 2
    assert summary["Active"] == 2
    assert summary["Inactive"] == 0
    assert summary["On Leave"] == 0


def test_unknown_report_falls_back_to_complete(client, report_employees):
    response = _report_page(client, "does_not_exist")
    assert response.status_code == 200
    assert "Complete Employee Report" in response.get_data(as_text=True)


@pytest.mark.parametrize(
    "params",
    [
        {"hire_from": "not-a-date"},
        {"hire_to": "not-a-date"},
        {"hire_from": "2025-12-31", "hire_to": "2024-01-01"},
    ],
)
def test_invalid_report_dates_return_400(client, params):
    page = _report_page(client, "complete", **params)
    assert page.status_code == 400

    export = client.get(
        "/reports/export", query_string={"report": "complete", **params}
    )
    assert export.status_code == 400


def test_complete_csv_has_bom_headers_and_all_rows(
    client, report_employees
):
    response, rows = _csv_rows(client, "complete")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert response.headers["Content-Type"].startswith("text/csv")
    assert (
        response.headers["Content-Disposition"]
        == f'attachment; filename="employee_complete_{date.today():%Y%m%d}.csv"'
    )
    assert body.startswith("﻿")
    assert rows[0] == [
        "Employee ID",
        "Employee",
        "Department",
        "Job Title",
        "Type",
        "Status",
        "Hire Date",
        "Email",
        "Phone",
    ]
    assert len(rows) - 1 == 4
    emails = {row[7] for row in rows[1:]}
    assert emails == {
        "alice@example.com",
        "bob@example.com",
        "carol@example.com",
        "dave@example.com",
    }


def test_csv_respects_filters(client, report_employees):
    _, department_rows = _csv_rows(
        client,
        "complete",
        department=report_employees["human_resources"],
    )
    assert len(department_rows) - 1 == 2
    assert {row[7] for row in department_rows[1:]} == {
        "carol@example.com",
        "dave@example.com",
    }

    _, active_rows = _csv_rows(client, "complete", status="Active")
    assert len(active_rows) - 1 == 2

    _, contract_rows = _csv_rows(client, "complete", type="Contract")
    assert len(contract_rows) - 1 == 1
    assert contract_rows[1][7] == "bob@example.com"


def test_csv_aggregate_reports_have_grouped_grain(client, report_employees):
    _, department_rows = _csv_rows(client, "department")
    assert len(department_rows) - 1 == 2
    assert department_rows[0][0] == "Code"
    assert "Email" not in department_rows[0]

    _, type_rows = _csv_rows(client, "employment_type")
    assert len(type_rows) - 1 == 3
    assert type_rows[0][0] == "Employment Type"
    assert "Email" not in type_rows[0]


def test_csv_formula_injection_is_neutralised(
    make_employee, department_id, client, report_employees
):
    dangerous_titles = ["=SUM(A1)", "+CMD", "-2+3", "@SUM", "\t=1+1"]
    emails = []
    for index, title in enumerate(dangerous_titles):
        email = f"formula{index}@example.com"
        emails.append(email)
        make_employee(
            department_id=department_id,
            email=email,
            job_title=title,
        )

    _, rows = _csv_rows(client, "complete")
    header = rows[0]
    email_index = header.index("Email")
    title_index = header.index("Job Title")
    phone_index = header.index("Phone")

    by_email = {row[email_index]: row for row in rows[1:]}
    for email in emails:
        assert by_email[email][title_index].startswith("'")
    assert all(row[phone_index].startswith("'") for row in rows[1:])


def test_csv_and_ui_row_counts_agree(client, report_employees):
    page = _report_page(client, "complete").get_data(as_text=True)
    _, rows = _csv_rows(client, "complete")
    assert "Showing all 4 row(s) matching the filters." in page
    assert len(rows) - 1 == 4


def test_empty_report_and_csv(client):
    page = _report_page(client, "complete")
    assert page.status_code == 200
    assert "No records for this report" in page.get_data(as_text=True)

    response, rows = _csv_rows(client, "complete")
    assert response.status_code == 200
    assert len(rows) == 1
    assert rows[0][0] == "Employee ID"


def test_department_report_includes_empty_departments(
    make_department, client, report_employees
):
    make_department(
        department_code="OPS",
        department_name="Operations",
        description="No employees yet.",
    )
    _, rows = _csv_rows(client, "department")
    data = {row[1]: row for row in rows[1:]}
    assert data["Operations"][2:] == ["0", "0", "0", "0"]


def test_status_filter_is_hidden_for_forced_status_reports(
    client, report_employees
):
    text = _report_page(client, "active").get_data(as_text=True)
    assert 'name="status"' not in text

    complete = _report_page(client, "complete").get_data(as_text=True)
    assert 'name="status"' in complete
