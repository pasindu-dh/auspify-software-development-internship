from datetime import date, timedelta

import database


def test_empty_dashboard_shows_zeroed_stats_and_empty_states(client):
    response = client.get("/")
    text = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Total Employees" in text
    assert "No employees yet" in text
    assert "No departments yet" in text
    assert "Quick actions" in text
    assert "Add an employee" in text


def test_dashboard_stats_match_database(
    client, app_ctx, department_id, make_department, make_employee
):
    human_resources = make_department(
        department_code="HR", department_name="Human Resources"
    )
    make_employee(
        department_id=department_id,
        employment_status="Active",
        hire_date=(date.today() - timedelta(days=3)).isoformat(),
    )
    make_employee(
        department_id=department_id,
        email="leave@example.com",
        employment_status="On Leave",
        hire_date=(date.today() - timedelta(days=100)).isoformat(),
    )
    make_employee(
        department_id=human_resources,
        email="inactive@example.com",
        employment_status="Inactive",
        hire_date=(date.today() - timedelta(days=40)).isoformat(),
    )

    stats = database.dashboard_stats()
    assert stats == {
        "total_employees": 3,
        "active_count": 1,
        "inactive_count": 1,
        "on_leave_count": 1,
        "recent_hire_count": 1,
        "total_departments": 2,
    }

    text = client.get("/").get_data(as_text=True)
    assert "Human Resources" in text
    assert "On Leave" in text
    assert "Inactive" in text


def test_department_distribution_counts_and_percentages(
    app_ctx, department_id, make_department, make_employee
):
    human_resources = make_department(
        department_code="HR", department_name="Human Resources"
    )
    make_employee(department_id=department_id)
    make_employee(department_id=department_id, email="second@example.com")
    make_employee(department_id=human_resources, email="third@example.com")
    make_department(department_code="OPS", department_name="Operations")

    distribution = database.department_distribution()
    by_name = {row["department_name"]: row for row in distribution}

    assert by_name["Engineering"]["employee_count"] == 2
    assert by_name["Human Resources"]["employee_count"] == 1
    assert by_name["Operations"]["employee_count"] == 0
    assert by_name["Operations"]["percentage"] == 0
    assert sum(row["percentage"] for row in distribution) == 100


def test_recent_hires_limit_and_order(
    app_ctx, department_id, make_employee
):
    for offset in range(1, 9):
        make_employee(
            department_id=department_id,
            first_name=f"Recent{offset}",
            last_name="Hire",
            email=f"recent{offset}@example.com",
            hire_date=(date.today() - timedelta(days=offset)).isoformat(),
        )

    recent = database.recent_hires(limit=6)
    assert len(recent) == 6
    assert [row["first_name"] for row in recent] == [
        "Recent1",
        "Recent2",
        "Recent3",
        "Recent4",
        "Recent5",
        "Recent6",
    ]
    hire_dates = [row["hire_date"] for row in recent]
    assert hire_dates == sorted(hire_dates, reverse=True)


def test_dashboard_renders_recent_employees_and_quick_links(
    client, department_id, make_employee
):
    make_employee(
        department_id=department_id,
        first_name="Alice",
        last_name="Zephyr",
        email="alice@example.com",
        job_title="Senior Engineer",
    )
    text = client.get("/").get_data(as_text=True)

    assert "Recently joined employees" in text
    assert "Alice Zephyr" in text
    assert "Senior Engineer" in text
    assert "Engineering" in text
    assert "Add an employee" in text
    assert "Employee directory" in text
    assert "Manage departments" in text
    assert "View reports" in text


def test_dashboard_new_hire_count_uses_last_30_days(app_ctx, department_id, make_employee):
    make_employee(
        department_id=department_id,
        hire_date=(date.today() - timedelta(days=5)).isoformat(),
    )
    make_employee(
        department_id=department_id,
        email="old@example.com",
        hire_date=(date.today() - timedelta(days=31)).isoformat(),
    )

    assert database.dashboard_stats()["recent_hire_count"] == 1


def test_dashboard_status_distribution_page_content(
    client, department_id, make_employee
):
    make_employee(
        department_id=department_id,
        first_name="Active",
        last_name="Person",
        email="active@example.com",
        employment_status="Active",
    )
    make_employee(
        department_id=department_id,
        first_name="Leave",
        last_name="Person",
        email="leave@example.com",
        employment_status="On Leave",
    )
    make_employee(
        department_id=department_id,
        first_name="Inactive",
        last_name="Person",
        email="inactive@example.com",
        employment_status="Inactive",
    )

    text = client.get("/").get_data(as_text=True)
    assert "Employment status" in text
    assert "Active Person" in text
    assert "Leave Person" in text
    assert "Inactive Person" in text
