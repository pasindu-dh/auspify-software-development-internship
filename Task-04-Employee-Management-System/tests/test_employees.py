import pytest

import database


def _raw_form(form: dict, **overrides) -> dict:
    data = {**form, **overrides}
    data.pop("csrf_token", None)
    return data


def test_add_employee_creates_record_and_redirects(
    client, submit, employee_form, fetchone
):
    response = submit("/employees/add", employee_form())
    assert response.status_code == 302

    row = fetchone(
        "SELECT * FROM employees WHERE email = ?", ("nimal.perera@example.com",)
    )
    assert row is not None
    assert row["employee_code"] == "EMP-0001"
    assert row["first_name"] == "Nimal"
    assert row["last_name"] == "Perera"
    assert row["email"] == "nimal.perera@example.com"
    assert row["employment_status"] == "Active"

    follow = client.get(response.headers["Location"])
    text = follow.get_data(as_text=True)
    assert follow.status_code == 200
    assert "EMP-0001" in text
    assert "was registered as EMP-0001" in text


def test_add_employee_normalises_email_and_optional_fields(
    submit, employee_form, fetchone
):
    response = submit(
        "/employees/add",
        employee_form(
            email="NIMAL.PERERA@EXAMPLE.COM",
            gender="",
            date_of_birth="",
            emergency_contact="",
            emergency_phone="",
            notes="",
        ),
    )
    assert response.status_code == 302

    row = fetchone(
        "SELECT * FROM employees WHERE email = ?", ("nimal.perera@example.com",)
    )
    assert row["email"] == "nimal.perera@example.com"
    assert row["gender"] is None
    assert row["date_of_birth"] is None
    assert row["emergency_contact"] is None
    assert row["emergency_phone"] is None
    assert row["notes"] == ""


@pytest.mark.parametrize(
    "field, message",
    [
        ("first_name", "First name is required."),
        ("last_name", "Last name is required."),
        ("email", "Email address is required."),
        ("phone", "Phone number is required."),
        ("address", "Address is required."),
        ("department_id", "Select a department."),
        ("job_title", "Job title is required."),
        ("employment_type", "Select an employment type."),
        ("hire_date", "Hire date is required."),
        ("employment_status", "Select an employment status."),
    ],
)
def test_add_employee_requires_all_required_fields(
    submit, employee_form, page_text, fetchone, field, message
):
    response = submit("/employees/add", employee_form(**{field: ""}))
    assert response.status_code == 400
    assert message in page_text(response)
    assert fetchone("SELECT COUNT(*) AS count FROM employees")["count"] == 0


@pytest.mark.parametrize(
    "field, value, message",
    [
        ("email", "not-an-email", "Enter a valid email address."),
        ("phone", "abc", "Enter a valid phone number"),
        ("gender", "Unknown", "Select a valid gender."),
        ("date_of_birth", "2099-01-01", "Date of birth cannot be in the future."),
        ("hire_date", "2099-01-01", "Hire date cannot be in the future."),
        ("date_of_birth", "2025-01-01", "Date of birth must be before the hire date."),
        ("date_of_birth", "2008-01-16", "at least 16 years old"),
        ("date_of_birth", "1923-01-15", "cannot exceed 100 years"),
        ("emergency_phone", "abc", "valid emergency phone number"),
        ("notes", "x" * 1001, "Notes must be 1,000 characters or fewer."),
        ("address", "x" * 256, "Address must be 255 characters or fewer."),
        ("job_title", "x", "Job title must be at least 2 characters."),
        ("department_id", "abc", "Select a valid department."),
        ("employment_type", "Freelance", "Select a valid employment type."),
        ("employment_status", "Retired", "Select a valid employment status."),
    ],
)
def test_add_employee_rejects_invalid_values(
    submit, employee_form, page_text, fetchone, field, value, message
):
    response = submit("/employees/add", employee_form(**{field: value}))
    assert response.status_code == 400
    assert message in page_text(response)
    assert fetchone("SELECT COUNT(*) AS count FROM employees")["count"] == 0


def test_age_boundaries_accept_16_and_100(submit, employee_form, fetchone):
    first = submit(
        "/employees/add",
        employee_form(
            email="age16@example.com",
            date_of_birth="2008-01-15",
        ),
    )
    second = submit(
        "/employees/add",
        employee_form(
            email="age100@example.com",
            date_of_birth="1924-01-15",
        ),
    )
    assert first.status_code == 302
    assert second.status_code == 302
    assert fetchone("SELECT COUNT(*) AS count FROM employees")["count"] == 2


def test_employee_codes_are_sequential_through_the_route(
    submit, employee_form, fetchone
):
    assert (
        submit(
            "/employees/add",
            employee_form(email="first@example.com"),
        ).status_code
        == 302
    )
    assert (
        submit(
            "/employees/add",
            employee_form(email="second@example.com"),
        ).status_code
        == 302
    )

    codes = [
        row["employee_code"]
        for row in [
            fetchone(
                "SELECT employee_code FROM employees WHERE email = ?",
                ("first@example.com",),
            ),
            fetchone(
                "SELECT employee_code FROM employees WHERE email = ?",
                ("second@example.com",),
            ),
        ]
    ]
    assert codes == ["EMP-0001", "EMP-0002"]


def test_duplicate_email_is_rejected_case_insensitively(
    make_employee, submit, employee_form, page_text, fetchone
):
    make_employee(email="taken@example.com")
    response = submit(
        "/employees/add",
        employee_form(email="TAKEN@example.com"),
    )
    assert response.status_code == 400
    assert "already registered" in page_text(response)
    assert fetchone("SELECT COUNT(*) AS count FROM employees")["count"] == 1


def test_department_must_exist(
    client, submit, employee_form, csrf_token, page_text, fetchone
):
    form = employee_form()
    department = form["department_id"]
    assert submit(f"/departments/{department}/delete").status_code == 302

    response = submit("/employees/add", form)
    assert response.status_code == 400
    assert "Select a valid department." in page_text(response)
    assert fetchone("SELECT COUNT(*) AS count FROM employees")["count"] == 0


def test_validation_failure_preserves_entered_values(
    submit, employee_form, page_text
):
    response = submit(
        "/employees/add",
        employee_form(first_name="Kasun", job_title=""),
    )
    text = page_text(response)
    assert response.status_code == 400
    assert 'value="Kasun"' in text
    assert "Job title is required." in text


def test_employee_detail_shows_profile_information(
    make_employee, client, fetchone, department_id
):
    employee_id = make_employee(
        department_id=department_id,
        first_name="Alice",
        last_name="Zephyr",
        email="alice@example.com",
        phone="+94 71 111 2222",
        job_title="Senior Engineer",
        notes="Excellent problem solver.",
    )
    row = fetchone("SELECT employee_code FROM employees WHERE id = ?", (employee_id,))
    response = client.get(f"/employees/{employee_id}")
    text = response.get_data(as_text=True)

    assert response.status_code == 200
    assert row["employee_code"] in text
    assert "Alice Zephyr" in text
    assert "alice@example.com" in text
    assert "+94 71 111 2222" in text
    assert "Engineering" in text
    assert "Senior Engineer" in text
    assert "Full-Time" in text
    assert "Active" in text
    assert "Excellent problem solver." in text
    assert "Registered on" in text


def test_missing_employee_routes_return_404(client, submit):
    assert client.get("/employees/999").status_code == 404
    assert client.get("/employees/999/edit").status_code == 404
    assert submit("/employees/999/delete").status_code == 404


def test_edit_employee_updates_fields_but_not_employee_code(
    submit, employee_form, fetchone, client
):
    assert submit("/employees/add", employee_form()).status_code == 302
    row = fetchone(
        "SELECT * FROM employees WHERE email = ?", ("nimal.perera@example.com",)
    )

    edit_page = client.get(f"/employees/{row['id']}/edit")
    assert edit_page.status_code == 200
    assert row["employee_code"] in edit_page.get_data(as_text=True)

    response = submit(
        f"/employees/{row['id']}/edit",
        employee_form(
            job_title="Senior Software Engineer",
            notes="Updated during review.",
        ),
        follow_redirects=True,
    )
    assert response.status_code == 200

    updated = fetchone("SELECT * FROM employees WHERE id = ?", (row["id"],))
    assert updated["employee_code"] == "EMP-0001"
    assert updated["job_title"] == "Senior Software Engineer"
    assert updated["notes"] == "Updated during review."
    assert "was updated" in response.get_data(as_text=True)


def test_edit_employee_allows_keeping_own_email(
    submit, employee_form, fetchone
):
    assert submit("/employees/add", employee_form()).status_code == 302
    row = fetchone(
        "SELECT * FROM employees WHERE email = ?", ("nimal.perera@example.com",)
    )

    response = submit(
        f"/employees/{row['id']}/edit",
        employee_form(email="nimal.perera@example.com"),
    )
    assert response.status_code == 302


def test_edit_employee_rejects_another_employees_email(
    submit, employee_form, page_text, fetchone
):
    assert (
        submit(
            "/employees/add",
            employee_form(email="first@example.com"),
        ).status_code
        == 302
    )
    assert (
        submit(
            "/employees/add",
            employee_form(email="second@example.com"),
        ).status_code
        == 302
    )
    first = fetchone(
        "SELECT id FROM employees WHERE email = ?", ("first@example.com",)
    )

    response = submit(
        f"/employees/{first['id']}/edit",
        employee_form(email="second@example.com"),
    )
    assert response.status_code == 400
    assert "already registered" in page_text(response)
    assert (
        fetchone(
            "SELECT email FROM employees WHERE id = ?", (first["id"],)
        )["email"]
        == "first@example.com"
    )


def test_edit_employee_can_clear_optional_fields(
    submit, employee_form, fetchone
):
    assert submit("/employees/add", employee_form()).status_code == 302
    row = fetchone(
        "SELECT * FROM employees WHERE email = ?", ("nimal.perera@example.com",)
    )

    response = submit(
        f"/employees/{row['id']}/edit",
        employee_form(
            gender="",
            date_of_birth="",
            emergency_contact="",
            emergency_phone="",
            notes="",
        ),
    )
    assert response.status_code == 302

    updated = fetchone("SELECT * FROM employees WHERE id = ?", (row["id"],))
    assert updated["gender"] is None
    assert updated["date_of_birth"] is None
    assert updated["emergency_contact"] is None
    assert updated["emergency_phone"] is None
    assert updated["notes"] == ""


def test_delete_employee_removes_record_and_flashes(
    submit, employee_form, fetchone, client
):
    assert submit("/employees/add", employee_form()).status_code == 302
    row = fetchone(
        "SELECT * FROM employees WHERE email = ?", ("nimal.perera@example.com",)
    )

    response = submit(
        f"/employees/{row['id']}/delete", follow_redirects=True
    )
    text = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "was deleted" in text
    assert fetchone("SELECT COUNT(*) AS count FROM employees")["count"] == 0


def test_delete_employee_missing_returns_404(submit):
    assert submit("/employees/999/delete").status_code == 404


def test_delete_employee_rejects_get(client):
    assert client.get("/employees/1/delete").status_code == 405


def test_csrf_is_required_for_employee_posts(
    client, submit, employee_form, csrf_token, fetchone
):
    raw_add = _raw_form(employee_form())
    response = client.post("/employees/add", data=raw_add)
    assert response.status_code == 400
    assert fetchone("SELECT COUNT(*) AS count FROM employees")["count"] == 0

    invalid = dict(raw_add)
    invalid["csrf_token"] = "wrong-token"
    assert client.post("/employees/add", data=invalid).status_code == 400

    assert submit("/employees/add", employee_form()).status_code == 302
    row = fetchone(
        "SELECT * FROM employees WHERE email = ?", ("nimal.perera@example.com",)
    )

    raw_edit = _raw_form(employee_form(job_title="Hacked"), )
    assert (
        client.post(f"/employees/{row['id']}/edit", data=raw_edit).status_code
        == 400
    )
    assert (
        fetchone(
            "SELECT job_title FROM employees WHERE id = ?", (row["id"],)
        )["job_title"]
        == "Software Engineer"
    )

    assert (
        client.post(f"/employees/{row['id']}/delete", data={}).status_code
        == 400
    )
    assert fetchone("SELECT COUNT(*) AS count FROM employees")["count"] == 1


def test_forms_contain_csrf_hidden_input(client, submit, employee_form, fetchone):
    add_page = client.get("/employees/add").get_data(as_text=True)
    assert 'name="csrf_token"' in add_page

    assert submit("/employees/add", employee_form()).status_code == 302
    row = fetchone(
        "SELECT id FROM employees WHERE email = ?", ("nimal.perera@example.com",)
    )
    edit_page = client.get(f"/employees/{row['id']}/edit").get_data(as_text=True)
    assert 'name="csrf_token"' in edit_page


def test_employee_notes_are_html_escaped(
    submit, employee_form, client, fetchone
):
    assert (
        submit(
            "/employees/add",
            employee_form(notes='<script>alert("xss")</script>'),
        ).status_code
        == 302
    )
    row = fetchone(
        "SELECT id FROM employees WHERE email = ?", ("nimal.perera@example.com",)
    )
    text = client.get(f"/employees/{row['id']}").get_data(as_text=True)
    assert "&lt;script&gt;" in text
    assert '<script>alert("xss")</script>' not in text


def test_employee_list_renders_records(make_employee, client, department_id):
    make_employee(
        department_id=department_id,
        first_name="Alice",
        last_name="Zephyr",
        email="alice@example.com",
        phone="+94 71 111 2222",
        job_title="Senior Engineer",
    )
    response = client.get("/employees")
    text = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Alice Zephyr" in text
    assert "alice@example.com" in text
    assert "+94 71 111 2222" in text
    assert "Engineering" in text
    assert "Senior Engineer" in text
    assert "EMP-0001" in text


def test_employee_list_empty_states(make_employee, client):
    empty = client.get("/employees").get_data(as_text=True)
    assert "No employees registered yet" in empty

    make_employee()
    no_match = client.get("/employees?q=zzzzz").get_data(as_text=True)
    assert "No matching employees" in no_match


def test_employee_list_pagination_route(make_employee, client):
    for index in range(20):
        make_employee(
            first_name=f"Person{index:02d}",
            last_name="Pagination",
            email=f"listpage{index:02d}@example.com",
        )

    page_two = client.get("/employees?per_page=10&page=2").get_data(as_text=True)
    assert "Showing 11–20 of 20" in page_two

    clamped = client.get("/employees?per_page=10&page=99").get_data(as_text=True)
    assert "Showing 11–20 of 20" in clamped


def test_employee_edit_missing_returns_404(client):
    assert client.get("/employees/999/edit").status_code == 404
