import pytest


def _raw_form(form: dict) -> dict:
    data = dict(form)
    data.pop("csrf_token", None)
    return data


def test_add_department_via_form(submit, department_form, fetchone):
    response = submit("/departments/add", department_form())
    assert response.status_code == 302

    row = fetchone(
        "SELECT * FROM departments WHERE department_code = ?", ("ENG",)
    )
    assert row is not None
    assert row["department_name"] == "Engineering"
    assert row["description"] == "Software engineering and technology."


def test_department_code_is_normalised_to_uppercase(
    submit, department_form, fetchone
):
    response = submit(
        "/departments/add",
        department_form(
            department_code="eng",
            department_name="Engineering",
        ),
    )
    assert response.status_code == 302
    row = fetchone("SELECT * FROM departments WHERE department_code = 'ENG'")
    assert row is not None


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"department_code": ""}, "Department code is required."),
        ({"department_name": ""}, "Department name is required."),
        ({"department_code": "1AB"}, "Department code must be 2–12 characters"),
        ({"department_code": "A"}, "Department code must be 2–12 characters"),
        ({"department_code": "A" * 13}, "Department code must be 2–12 characters"),
        ({"department_name": "x"}, "Department name must be at least 2 characters."),
        ({"department_name": "x" * 81}, "Department name must be 80 characters or fewer."),
        ({"description": "x" * 501}, "Description must be 500 characters or fewer."),
    ],
)
def test_department_validation_errors(
    submit, department_form, page_text, fetchone, overrides, message
):
    response = submit("/departments/add", department_form(**overrides))
    assert response.status_code == 400
    assert message in page_text(response)
    assert fetchone("SELECT COUNT(*) AS count FROM departments")["count"] == 0


def test_duplicate_department_code_is_rejected_case_insensitively(
    submit, department_form, page_text, fetchone
):
    assert submit("/departments/add", department_form()).status_code == 302
    response = submit(
        "/departments/add",
        department_form(
            department_code="eng",
            department_name="Another Team",
        ),
    )
    assert response.status_code == 400
    assert "code already exists" in page_text(response)
    assert fetchone("SELECT COUNT(*) AS count FROM departments")["count"] == 1


def test_duplicate_department_name_is_rejected_case_insensitively(
    submit, department_form, page_text, fetchone
):
    assert submit("/departments/add", department_form()).status_code == 302
    response = submit(
        "/departments/add",
        department_form(
            department_code="ENG2",
            department_name="engineering",
        ),
    )
    assert response.status_code == 400
    assert "name already exists" in page_text(response)
    assert fetchone("SELECT COUNT(*) AS count FROM departments")["count"] == 1


def test_edit_department_via_inline_form(
    client, submit, department_form, fetchone, page_text
):
    assert submit("/departments/add", department_form()).status_code == 302
    row = fetchone("SELECT id FROM departments WHERE department_code = 'ENG'")

    edit_page = client.get(f"/departments?edit={row['id']}")
    edit_text = page_text(edit_page)
    assert edit_page.status_code == 200
    assert "Edit department" in edit_text
    assert 'value="Engineering"' in edit_text

    response = submit(
        f"/departments/{row['id']}/edit",
        department_form(
            department_code="HR",
            department_name="Human Resources",
            description="People team.",
        ),
    )
    assert response.status_code == 302

    updated = fetchone("SELECT * FROM departments WHERE id = ?", (row["id"],))
    assert updated["department_code"] == "HR"
    assert updated["department_name"] == "Human Resources"
    assert updated["description"] == "People team."


def test_edit_department_allows_keeping_own_name(
    submit, department_form, fetchone
):
    assert submit("/departments/add", department_form()).status_code == 302
    row = fetchone("SELECT id FROM departments WHERE department_code = 'ENG'")

    response = submit(
        f"/departments/{row['id']}/edit",
        department_form(department_name="Engineering"),
    )
    assert response.status_code == 302


def test_edit_department_rejects_duplicate_code(
    submit, department_form, page_text, fetchone
):
    assert submit("/departments/add", department_form()).status_code == 302
    assert (
        submit(
            "/departments/add",
            department_form(
                department_code="HR",
                department_name="Human Resources",
            ),
        ).status_code
        == 302
    )
    engineering = fetchone(
        "SELECT id FROM departments WHERE department_code = 'ENG'"
    )
    response = submit(
        f"/departments/{engineering['id']}/edit",
        department_form(
            department_code="hr",
            department_name="Engineering",
        ),
    )
    assert response.status_code == 400
    assert "code already exists" in page_text(response)
    assert (
        fetchone(
            "SELECT department_code FROM departments WHERE id = ?",
            (engineering["id"],),
        )["department_code"]
        == "ENG"
    )


def test_edit_department_rejects_duplicate_name(
    submit, department_form, page_text, fetchone
):
    assert submit("/departments/add", department_form()).status_code == 302
    assert (
        submit(
            "/departments/add",
            department_form(
                department_code="HR",
                department_name="Human Resources",
            ),
        ).status_code
        == 302
    )
    engineering = fetchone(
        "SELECT id FROM departments WHERE department_code = 'ENG'"
    )
    response = submit(
        f"/departments/{engineering['id']}/edit",
        department_form(
            department_code="ENG",
            department_name="human resources",
        ),
    )
    assert response.status_code == 400
    assert "name already exists" in page_text(response)


def test_departments_page_shows_counts_and_search(
    make_department, make_employee, client
):
    engineering = make_department(
        department_code="ENG", department_name="Engineering"
    )
    make_employee(department_id=engineering)
    make_department(department_code="HR", department_name="Human Resources")

    page = client.get("/departments").get_data(as_text=True)
    assert "Engineering" in page
    assert "Human Resources" in page
    assert "1" in page

    filtered = client.get("/departments?q=Human").get_data(as_text=True)
    assert "Human Resources" in filtered
    assert "Engineering" not in filtered

    no_match = client.get("/departments?q=zzzzz").get_data(as_text=True)
    assert "No matching departments" in no_match


def test_departments_page_empty_state(client):
    text = client.get("/departments").get_data(as_text=True)
    assert "No departments yet" in text


def test_delete_empty_department(submit, department_form, fetchone):
    assert submit("/departments/add", department_form()).status_code == 302
    row = fetchone("SELECT id FROM departments WHERE department_code = 'ENG'")

    response = submit(f"/departments/{row['id']}/delete", follow_redirects=True)
    assert response.status_code == 200
    assert "Department deleted successfully" in response.get_data(as_text=True)
    assert fetchone("SELECT COUNT(*) AS count FROM departments")["count"] == 0


def test_delete_department_with_employees_is_blocked(
    make_department, make_employee, submit, fetchone, client
):
    department = make_department()
    employee = make_employee(department_id=department)

    response = submit(
        f"/departments/{department}/delete", follow_redirects=True
    )
    text = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "assigned" in text
    assert fetchone(
        "SELECT COUNT(*) AS count FROM departments WHERE id = ?", (department,)
    )["count"] == 1
    assert fetchone(
        "SELECT COUNT(*) AS count FROM employees WHERE id = ?", (employee,)
    )["count"] == 1

    page = client.get("/departments").get_data(as_text=True)
    assert "Reassign employees" in page


def test_delete_missing_department_returns_404(submit):
    assert submit("/departments/999/delete").status_code == 404


def test_departments_add_endpoint_rejects_get(client):
    assert client.get("/departments/add").status_code == 405


def test_missing_department_edit_returns_404(client):
    assert client.get("/departments?edit=999").status_code == 404
    assert client.get("/departments?edit=abc").status_code == 404


def test_department_form_contains_csrf_token(client):
    text = client.get("/departments").get_data(as_text=True)
    assert 'name="csrf_token"' in text


def test_csrf_is_required_for_department_posts(
    client, submit, department_form, csrf_token, fetchone
):
    raw_add = _raw_form(department_form())
    response = client.post("/departments/add", data=raw_add)
    assert response.status_code == 400
    assert fetchone("SELECT COUNT(*) AS count FROM departments")["count"] == 0

    assert submit("/departments/add", department_form()).status_code == 302
    row = fetchone("SELECT id FROM departments WHERE department_code = 'ENG'")

    raw_edit = _raw_form(
        department_form(department_code="HR", department_name="Human Resources")
    )
    assert (
        client.post(f"/departments/{row['id']}/edit", data=raw_edit).status_code
        == 400
    )
    assert (
        fetchone(
            "SELECT department_code FROM departments WHERE id = ?",
            (row["id"],),
        )["department_code"]
        == "ENG"
    )

    assert (
        client.post(f"/departments/{row['id']}/delete", data={}).status_code
        == 400
    )
    assert fetchone("SELECT COUNT(*) AS count FROM departments")["count"] == 1
