"""Automated tests for the Student Management System.

Run from the project root:

    python -m unittest discover -s tests -v

The suite uses Flask's test client and a throwaway SQLite database per test,
so it never touches the real instance/student_management.db file.
"""

from __future__ import annotations

import os
import tempfile
import unittest

import database
from app import create_app


VALID_STUDENT = {
    "full_name": "Amara Perera",
    "email": "amara.perera@example.com",
    "phone": "+94 71 234 5678",
    "gender": "Female",
    "date_of_birth": "2003-05-14",
    "course": "Computer Science",
    "address": "24 Temple Road, Colombo",
}


class StudentManagementTests(unittest.TestCase):
    """Exercise the HTTP routes and the persistence layer together."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.database_path = os.path.join(self.temp_dir.name, "test_students.db")
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "DATABASE": self.database_path,
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def add_student(self, **overrides):
        payload = {**VALID_STUDENT, **overrides}
        return self.client.post("/students/add", data=payload)

    def students_in_db(self):
        with self.app.app_context():
            return database.list_students()

    @staticmethod
    def html(response):
        return response.get_data(as_text=True)

    # ------------------------------------------------------------------
    # Initialisation and dashboard
    # ------------------------------------------------------------------

    def test_database_and_schema_are_created_automatically(self):
        self.assertTrue(os.path.exists(self.database_path))
        with self.app.app_context():
            row = database.get_db().execute(
                "SELECT name FROM sqlite_master "
                "WHERE type = 'table' AND name = 'students'"
            ).fetchone()
        self.assertIsNotNone(row)

    def test_dashboard_renders_empty_state(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        page = self.html(response)
        self.assertIn("Welcome back, Administrator", page)
        self.assertIn("No students yet", page)
        self.assertIn('<strong class="stat-value">0</strong>', page)

    def test_dashboard_reflects_registered_students(self):
        self.add_student()
        response = self.client.get("/")
        page = self.html(response)
        self.assertEqual(response.status_code, 200)
        self.assertIn('<strong class="stat-value">1</strong>', page)
        self.assertIn("Amara Perera", page)

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------

    def test_add_student_successfully(self):
        response = self.add_student()
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/students"))

        records = self.students_in_db()
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record["full_name"], VALID_STUDENT["full_name"])
        self.assertEqual(record["email"], VALID_STUDENT["email"].lower())
        self.assertEqual(record["course"], VALID_STUDENT["course"])
        self.assertIsNotNone(record["created_at"])

        page = self.html(self.client.get("/students"))
        self.assertIn("Amara Perera", page)
        self.assertIn("STU-0001", page)
        self.assertIn("was registered successfully", page)

    def test_duplicate_email_is_rejected_case_insensitively(self):
        self.add_student()
        response = self.add_student(
            full_name="Another Student",
            email=VALID_STUDENT["email"].upper(),
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("already exists", self.html(response))
        self.assertEqual(len(self.students_in_db()), 1)

    def test_invalid_email_is_rejected(self):
        invalid_emails = (
            "not-an-email",
            "user@",
            "@example.com",
            "user@example",
            "user name@example.com",
            "user..name@example.com",
            "user@example..com",
            ".user@example.com",
            "user.@example.com",
            "user@-example.com",
            "user@example-.com",
        )
        for email in invalid_emails:
            with self.subTest(email=email):
                response = self.add_student(email=email)
                self.assertEqual(response.status_code, 400)
                self.assertIn("Enter a valid email address", self.html(response))
        self.assertEqual(self.students_in_db(), [])

    def test_common_valid_email_formats_are_accepted(self):
        valid_emails = (
            "student.two+tag@example.co.uk",
            "STUDENT.THREE@EXAMPLE.COM",
            "student_four@mail.example.io",
        )
        for index, email in enumerate(valid_emails):
            with self.subTest(email=email):
                response = self.add_student(
                    full_name=f"Valid Email {index}",
                    email=email,
                    phone=f"+94 71 000 00{index:02d}",
                )
                self.assertEqual(response.status_code, 302)
        self.assertEqual(len(self.students_in_db()), len(valid_emails))

    def test_required_fields_are_validated(self):
        response = self.client.post("/students/add", data={})
        page = self.html(response)
        self.assertEqual(response.status_code, 400)
        for message in (
            "Full name is required.",
            "Email address is required.",
            "Phone number is required.",
            "Select a gender.",
            "Date of birth is required.",
            "Course is required.",
        ):
            self.assertIn(message, page)
        self.assertEqual(self.students_in_db(), [])

    def test_invalid_phone_and_future_date_are_rejected(self):
        response = self.add_student(
            phone="12ab",
            date_of_birth="2099-01-01",
        )
        page = self.html(response)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Enter a valid phone number", page)
        self.assertIn("Date of birth cannot be in the future.", page)
        self.assertEqual(self.students_in_db(), [])

    def test_validation_errors_preserve_entered_values(self):
        response = self.add_student(email="broken-email")
        page = self.html(response)
        self.assertIn('value="Amara Perera"', page)
        self.assertIn('value="broken-email"', page)
        self.assertIn("is-invalid", page)

    # ------------------------------------------------------------------
    # List and search
    # ------------------------------------------------------------------

    def test_view_all_and_search_by_every_supported_field(self):
        self.add_student()
        self.add_student(
            full_name="John Smith",
            email="john.smith@example.com",
            phone="+1 555 010 2345",
            gender="Male",
            date_of_birth="2001-02-03",
            course="Information Technology",
            address="",
        )

        directory = self.html(self.client.get("/students"))
        self.assertIn("Amara Perera", directory)
        self.assertIn("John Smith", directory)

        by_name = self.html(
            self.client.get("/students", query_string={"q": "amara"})
        )
        self.assertIn("Amara Perera", by_name)
        self.assertNotIn("John Smith", by_name)

        by_email = self.html(
            self.client.get(
                "/students", query_string={"q": "john.smith@example.com"}
            )
        )
        self.assertIn("John Smith", by_email)
        self.assertNotIn("Amara Perera", by_email)

        by_course = self.html(
            self.client.get(
                "/students", query_string={"q": "Information Technology"}
            )
        )
        self.assertIn("John Smith", by_course)
        self.assertNotIn("Amara Perera", by_course)

        by_id = self.html(
            self.client.get("/students", query_string={"q": "STU-0001"})
        )
        self.assertIn("Amara Perera", by_id)
        self.assertNotIn("John Smith", by_id)

    def test_search_with_no_results_shows_helpful_message(self):
        self.add_student()
        response = self.client.get(
            "/students", query_string={"q": "does-not-exist"}
        )
        page = self.html(response)
        self.assertEqual(response.status_code, 200)
        self.assertIn("No matching students", page)

    def test_search_is_safe_against_sql_injection(self):
        self.add_student()
        response = self.client.get(
            "/students", query_string={"q": "' OR 1=1 --"}
        )
        page = self.html(response)
        self.assertEqual(response.status_code, 200)
        self.assertIn("No matching students", page)
        self.assertEqual(len(self.students_in_db()), 1)

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    def test_edit_form_is_prefilled_and_updates_record(self):
        self.add_student()
        student_id = self.students_in_db()[0]["id"]

        edit_page = self.client.get(f"/students/{student_id}/edit")
        edit_html = self.html(edit_page)
        self.assertEqual(edit_page.status_code, 200)
        self.assertIn('value="Amara Perera"', edit_html)
        self.assertIn("STU-0001", edit_html)

        response = self.client.post(
            f"/students/{student_id}/edit",
            data={
                **VALID_STUDENT,
                "full_name": "Amara K. Perera",
                "course": "Data Science",
            },
        )
        self.assertEqual(response.status_code, 302)

        record = self.students_in_db()[0]
        self.assertEqual(record["full_name"], "Amara K. Perera")
        self.assertEqual(record["course"], "Data Science")

        directory = self.html(self.client.get("/students"))
        self.assertIn("was updated successfully", directory)
        self.assertIn("Amara K. Perera", directory)

    def test_edit_rejects_email_already_used_by_another_student(self):
        self.add_student()
        self.add_student(
            full_name="John Smith",
            email="john.smith@example.com",
            phone="+1 555 010 2345",
            gender="Male",
            date_of_birth="2001-02-03",
            course="Information Technology",
            address="",
        )
        records = self.students_in_db()
        john = next(record for record in records if record["full_name"] == "John Smith")

        response = self.client.post(
            f"/students/{john['id']}/edit",
            data={
                "full_name": "John Smith",
                "email": VALID_STUDENT["email"],
                "phone": "+1 555 010 2345",
                "gender": "Male",
                "date_of_birth": "2001-02-03",
                "course": "Information Technology",
                "address": "",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("already exists", self.html(response))

        unchanged = self.students_in_db()
        john_after = next(record for record in unchanged if record["id"] == john["id"])
        self.assertEqual(john_after["email"], "john.smith@example.com")

    # ------------------------------------------------------------------
    # Delete and missing records
    # ------------------------------------------------------------------

    def test_delete_student(self):
        self.add_student()
        student_id = self.students_in_db()[0]["id"]

        response = self.client.post(f"/students/{student_id}/delete")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.students_in_db(), [])

        directory = self.html(self.client.get("/students"))
        self.assertIn("was deleted successfully", directory)
        self.assertIn("No students registered yet", directory)

    def test_non_existing_student_ids_return_404(self):
        edit_response = self.client.get("/students/9999/edit")
        delete_response = self.client.post("/students/9999/delete")
        self.assertEqual(edit_response.status_code, 404)
        self.assertEqual(delete_response.status_code, 404)
        self.assertIn("404", self.html(edit_response))

        get_delete_response = self.client.get("/students/9999/delete")
        self.assertEqual(get_delete_response.status_code, 405)
        self.assertIn("405", self.html(get_delete_response))

    # ------------------------------------------------------------------
    # Persistence and output escaping
    # ------------------------------------------------------------------

    def test_records_persist_across_application_restart(self):
        self.add_student()

        restarted_app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "DATABASE": self.database_path,
            }
        )
        restarted_client = restarted_app.test_client()
        page = self.html(restarted_client.get("/students"))
        self.assertIn("Amara Perera", page)
        self.assertIn("STU-0001", page)

    def test_user_content_is_html_escaped(self):
        payload = "<script>alert(1)</script>"
        self.add_student(full_name=payload)

        page = self.html(self.client.get("/students"))
        self.assertNotIn(payload, page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)


if __name__ == "__main__":
    unittest.main(verbosity=2)
