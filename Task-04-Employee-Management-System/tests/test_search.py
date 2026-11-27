import pytest

import database


@pytest.fixture()
def search_employees(make_employee, department_id, make_department):
    human_resources = make_department(
        department_code="HR",
        department_name="Human Resources",
        description="People team.",
    )
    alice = make_employee(
        department_id=department_id,
        first_name="Alice",
        last_name="Zephyr",
        email="alice@example.com",
        phone="+94 71 111 2222",
        job_title="Senior Engineer",
        employment_status="Active",
        employment_type="Full-Time",
        hire_date="2020-01-10",
    )
    bob = make_employee(
        department_id=human_resources,
        first_name="Bob",
        last_name="Yilmaz",
        email="bob@example.com",
        phone="+94 77 333 4444",
        job_title="HR Manager",
        employment_status="On Leave",
        employment_type="Contract",
        hire_date="2023-06-15",
    )
    carol = make_employee(
        department_id=department_id,
        first_name="Carol",
        last_name="Xavier",
        email="carol@example.com",
        phone="+94 76 555 6666",
        job_title="QA Engineer",
        employment_status="Inactive",
        employment_type="Part-Time",
        hire_date="2024-02-20",
    )
    return {
        "engineering": department_id,
        "human_resources": human_resources,
        "alice": alice,
        "bob": bob,
        "carol": carol,
    }


def _rows(app_ctx, **filters):
    rows, _ = database.list_employees(filters, page=1, per_page=50)
    return rows


def _names(rows):
    return [row["full_name"] for row in rows]


def test_search_by_employee_code_and_id(app_ctx, search_employees):
    assert _names(_rows(app_ctx, q="EMP-0001")) == ["Alice Zephyr"]
    assert _names(_rows(app_ctx, q="emp-1")) == ["Alice Zephyr"]
    assert _names(_rows(app_ctx, q="1")) == ["Alice Zephyr"]


def test_search_by_first_last_and_full_name(app_ctx, search_employees):
    assert _names(_rows(app_ctx, q="Alice")) == ["Alice Zephyr"]
    assert _names(_rows(app_ctx, q="Zephyr")) == ["Alice Zephyr"]
    assert _names(_rows(app_ctx, q="Alice Zephyr")) == ["Alice Zephyr"]
    assert _names(_rows(app_ctx, q="Zephyr Alice")) == ["Alice Zephyr"]


def test_search_is_case_insensitive(app_ctx, search_employees):
    assert _names(_rows(app_ctx, q="alice zephyr")) == ["Alice Zephyr"]
    assert _names(_rows(app_ctx, q="ALICE")) == ["Alice Zephyr"]
    assert _names(_rows(app_ctx, q="bOb@ExAmPlE.cOm")) == ["Bob Yilmaz"]


def test_search_by_email_phone_department_and_job_title(
    app_ctx, search_employees
):
    assert _names(_rows(app_ctx, q="alice@example.com")) == ["Alice Zephyr"]
    assert _names(_rows(app_ctx, q="+94 71 111 2222")) == ["Alice Zephyr"]
    assert _names(_rows(app_ctx, q="94711112222")) == ["Alice Zephyr"]
    assert _names(_rows(app_ctx, q="Engineering")) == ["Carol Xavier", "Alice Zephyr"]
    assert _names(_rows(app_ctx, q="ENG")) == ["Carol Xavier", "Alice Zephyr"]
    assert _names(_rows(app_ctx, q="Human Resources")) == ["Bob Yilmaz"]
    assert _names(_rows(app_ctx, q="HR Manager")) == ["Bob Yilmaz"]


def test_search_wildcards_are_treated_literally(app_ctx, search_employees):
    assert _rows(app_ctx, q="%") == []
    assert _rows(app_ctx, q="_") == []


def test_filter_by_department(app_ctx, search_employees):
    engineering = _rows(app_ctx, department_id=search_employees["engineering"])
    human_resources = _rows(
        app_ctx, department_id=search_employees["human_resources"]
    )
    assert _names(engineering) == ["Carol Xavier", "Alice Zephyr"]
    assert _names(human_resources) == ["Bob Yilmaz"]


def test_filter_by_employment_status(app_ctx, search_employees):
    assert _names(_rows(app_ctx, employment_status="Active")) == ["Alice Zephyr"]
    assert _names(_rows(app_ctx, employment_status="On Leave")) == ["Bob Yilmaz"]
    assert _names(_rows(app_ctx, employment_status="Inactive")) == ["Carol Xavier"]
    # An unknown filter value is ignored rather than producing an error.
    assert len(_rows(app_ctx, employment_status="Unknown")) == 3


def test_filter_by_employment_type(app_ctx, search_employees):
    assert _names(_rows(app_ctx, employment_type="Full-Time")) == ["Alice Zephyr"]
    assert _names(_rows(app_ctx, employment_type="Contract")) == ["Bob Yilmaz"]
    assert _names(_rows(app_ctx, employment_type="Part-Time")) == ["Carol Xavier"]


def test_filter_by_hire_date_range_is_inclusive(app_ctx, search_employees):
    rows = _rows(app_ctx, hire_from="2023-06-15", hire_to="2024-02-20")
    assert _names(rows) == ["Carol Xavier", "Bob Yilmaz"]

    exact = _rows(app_ctx, hire_from="2020-01-10", hire_to="2020-01-10")
    assert _names(exact) == ["Alice Zephyr"]


def test_combined_filters_intersect(app_ctx, search_employees):
    assert _names(
        _rows(
            app_ctx,
            department_id=search_employees["engineering"],
            employment_status="Active",
        )
    ) == ["Alice Zephyr"]
    assert _names(
        _rows(
            app_ctx,
            department_id=search_employees["engineering"],
            employment_type="Part-Time",
        )
    ) == ["Carol Xavier"]
    assert _names(
        _rows(
            app_ctx,
            employment_status="On Leave",
            employment_type="Contract",
        )
    ) == ["Bob Yilmaz"]


def test_sort_by_name_direction_and_hire_date(app_ctx, search_employees):
    ascending = _rows(app_ctx, sort="name", order="asc")
    descending = _rows(app_ctx, sort="name", order="desc")
    assert _names(ascending) == ["Carol Xavier", "Bob Yilmaz", "Alice Zephyr"]
    assert _names(descending) == ["Alice Zephyr", "Bob Yilmaz", "Carol Xavier"]

    recent = _rows(app_ctx, sort="hire_date", order="desc")
    assert _names(recent) == ["Carol Xavier", "Bob Yilmaz", "Alice Zephyr"]


def test_sort_by_status_follows_active_on_leave_inactive(app_ctx, search_employees):
    rows = _rows(app_ctx, sort="status", order="asc")
    assert _names(rows) == ["Alice Zephyr", "Bob Yilmaz", "Carol Xavier"]


def test_invalid_sort_falls_back_to_name(app_ctx, search_employees):
    rows = _rows(app_ctx, sort="not-a-column", order="sideways")
    assert _names(rows) == ["Carol Xavier", "Bob Yilmaz", "Alice Zephyr"]


def test_sql_injection_shaped_sort_is_ignored(
    client, search_employees, fetchone
):
    response = client.get("/employees?sort=name%3BDROP%20TABLE%20employees")
    assert response.status_code == 200
    assert fetchone("SELECT COUNT(*) AS count FROM employees")["count"] == 3


def test_pagination_limits_and_clamps(make_employee, app_ctx, department_id):
    for index in range(20):
        make_employee(
            department_id=department_id,
            first_name=f"Pagination{index:02d}",
            last_name="Person",
            email=f"pagination{index:02d}@example.com",
        )

    rows, total = database.list_employees({}, page=1, per_page=10)
    assert total == 20
    assert len(rows) == 10

    rows, total = database.list_employees({}, page=2, per_page=10)
    assert total == 20
    assert len(rows) == 10

    rows, total = database.list_employees({}, page=3, per_page=10)
    assert total == 20
    assert len(rows) == 10

    rows, total = database.list_employees({}, page=1, per_page=15)
    assert len(rows) == 15
    assert total == 20


def test_pagination_route_preserves_active_filters(
    make_employee, client, department_id
):
    for index in range(20):
        make_employee(
            department_id=department_id,
            first_name=f"Filtered{index:02d}",
            last_name="Employee",
            email=f"filtered{index:02d}@example.com",
            job_title="Filtered Role",
        )

    response = client.get(
        f"/employees?q=Filtered&department={department_id}&per_page=10"
    )
    text = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Showing 1–10 of 20" in text
    assert "q=Filtered" in text
    assert f"department={department_id}" in text
    assert "page=2" in text


def test_invalid_page_and_per_page_are_clamped_and_defaulted(
    make_employee, client, department_id
):
    for index in range(20):
        make_employee(
            department_id=department_id,
            email=f"clamp{index:02d}@example.com",
        )

    response = client.get("/employees?per_page=999&page=0")
    text = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Showing 1–15 of 20" in text


def test_no_match_state_and_filter_display(client, search_employees):
    response = client.get("/employees?q=zzzzzz")
    text = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "No matching employees" in text
    assert "Clear filters" in text


def test_route_filters_render_matching_employees(client, search_employees):
    on_leave = client.get("/employees?status=On+Leave").get_data(as_text=True)
    assert "Bob Yilmaz" in on_leave
    assert "Alice Zephyr" not in on_leave

    engineering = client.get(
        f"/employees?department={search_employees['engineering']}"
    ).get_data(as_text=True)
    assert "Alice Zephyr" in engineering
    assert "Carol Xavier" in engineering
    assert "Bob Yilmaz" not in engineering


def test_sql_injection_shaped_search_is_treated_as_data(
    client, search_employees
):
    response = client.get("/employees?q=%27%20OR%201%3D1%20--")
    text = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "No matching employees" in text
