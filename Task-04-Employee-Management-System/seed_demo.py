"""Seed the Employee Management System with realistic demo data.

Usage (from the project root, with the virtual environment active):

    python seed_demo.py            # add missing demo records
    python seed_demo.py --reset    # drop all records, then reseed

The application itself always starts with an empty database; demo data is
created only when this script is run explicitly.  Every record is written
through the same database functions used by the application, so all
constraints and generated employee codes are respected.
"""

from __future__ import annotations

import argparse
import random
import re
from datetime import date, timedelta

import database
from app import create_app

RANDOM_SEED = 20261127

DEPARTMENTS = [
    ("HR", "Human Resources", "Recruitment, onboarding, payroll administration and employee relations."),
    ("ENG", "Engineering", "Software development, quality assurance and technical platform work."),
    ("FIN", "Finance", "Accounting, budgeting, procurement and financial reporting."),
    ("SLS", "Sales", "Client relationships, account management and revenue growth."),
    ("MKT", "Marketing", "Brand, communications, campaigns and market research."),
    ("OPS", "Operations", "Facilities, logistics and day-to-day operational support."),
]

FIRST_NAMES = [
    "Nimal", "Kasun", "Dilani", "Anjali", "Tharindu", "Sanduni", "Ruwan",
    "Ishara", "Chamara", "Nadeesha", "Sahan", "Kavindi", "Dinesh", "Hasini",
    "Amila", "Thilini", "Janith", "Sachini", "Lahiru", "Piumi", "Ravindu",
    "Malsha", "Akila", "Nethmi", "Sanjaya", "Upeksha", "Bimal", "Rashmi",
    "Ashan", "Yasara",
]

LAST_NAMES = [
    "Perera", "Silva", "Fernando", "Jayasuriya", "Wickramasinghe", "Bandara",
    "Rathnayake", "Gunawardena", "Karunaratne", "Dissanayake", "Peiris",
    "Weerasinghe", "Herath", "Mendis", "Samarasinghe", "Tennakoon",
    "Ekanayake", "Rajapaksa", "Amarasinghe", "Kumarasiri",
]

CITIES = [
    "Colombo 03", "Colombo 05", "Nugegoda", "Rajagiriya", "Kandy",
    "Galle", "Negombo", "Kelaniya", "Mount Lavinia", "Dehiwala",
]

STREETS = [
    "Galle Road", "Union Place", "Havelock Road", "Nawala Road",
    "Kandy Road", "High Level Road", "Baseline Road", "Temple Road",
]

TITLES = {
    "HR": ["HR Executive", "Recruitment Officer", "HR Manager", "People Operations Analyst"],
    "ENG": ["Software Engineer", "Senior Software Engineer", "QA Engineer", "DevOps Engineer", "Engineering Manager"],
    "FIN": ["Accounts Executive", "Financial Analyst", "Finance Manager", "Payroll Officer"],
    "SLS": ["Sales Executive", "Account Manager", "Sales Manager", "Business Development Officer"],
    "MKT": ["Marketing Executive", "Content Specialist", "Marketing Manager", "Brand Assistant"],
    "OPS": ["Operations Executive", "Logistics Coordinator", "Operations Manager", "Facilities Officer"],
}

EMERGENCY_CONTACTS = [
    ("Sunil Perera", "Father"),
    ("Chandrika Silva", "Mother"),
    ("Malini Fernando", "Spouse"),
    ("Rohan Jayasinghe", "Brother"),
    ("Nadeeka Bandara", "Sister"),
    ("Aruna Wickramasinghe", "Guardian"),
]

NOTES = [
    "Completed onboarding and probation review.",
    "Certified in workplace first aid.",
    "Currently mentoring two junior team members.",
    "Approved for remote work two days per week.",
    "Participated in the annual leadership development programme.",
    "Holds a professional qualification relevant to the role.",
]

RECENT_HIRE_OFFSETS = [0, 3, 7, 12, 16, 21, 25, 29]


def _slug(value: str) -> str:
    return re.sub(r"[^a-z]", "", value.lower())


def _hire_date_for(index: int) -> date:
    if index < len(RECENT_HIRE_OFFSETS):
        offset = RECENT_HIRE_OFFSETS[index]
    else:
        offset = 35 + ((index * 97) % 2200)
    return date.today() - timedelta(days=offset)


def _status_for(index: int) -> str:
    remainder = index % 20
    if remainder < 14:
        return "Active"
    if remainder < 17:
        return "On Leave"
    return "Inactive"


def _type_for(index: int) -> str:
    remainder = index % 10
    if remainder < 7:
        return "Full-Time"
    if remainder < 9:
        return "Contract"
    return "Part-Time"


def seed_demo_data() -> dict:
    random.seed(RANDOM_SEED)

    existing_departments = {
        department["department_code"].upper(): department
        for department in database.list_departments()
    }
    department_ids: dict[str, int] = {}
    departments_added = 0

    for code, name, description in DEPARTMENTS:
        existing = existing_departments.get(code)
        if existing:
            department_ids[code] = int(existing["id"])
            continue
        department_ids[code] = database.create_department(code, name, description)
        departments_added += 1

    employees_added = 0
    employees_skipped = 0

    for index in range(60):
        first_name = FIRST_NAMES[index % len(FIRST_NAMES)]
        last_name = LAST_NAMES[(index // len(FIRST_NAMES) + index) % len(LAST_NAMES)]
        email = f"{_slug(first_name)}.{_slug(last_name)}{index + 1:02d}@example.com"
        if database.get_employee_by_email(email) is not None:
            employees_skipped += 1
            continue

        department_code, department_name, _ = DEPARTMENTS[index % len(DEPARTMENTS)]
        hire_date = _hire_date_for(index)
        created_at = (hire_date - timedelta(days=(index % 5) + 1)).isoformat()

        date_of_birth = None
        if index % 5 != 0:
            age_years = 22 + (index % 25)
            date_of_birth = (
                hire_date - timedelta(days=age_years * 365 + (index % 30))
            ).isoformat()

        gender = None
        if index % 6 != 0:
            gender = "Male" if index % 2 == 0 else "Female"
            if index % 13 == 0:
                gender = "Other"

        emergency_contact = None
        emergency_phone = None
        if index % 3 != 0:
            contact_name, relationship = EMERGENCY_CONTACTS[
                index % len(EMERGENCY_CONTACTS)
            ]
            emergency_contact = f"{contact_name} ({relationship})"
            emergency_phone = f"+94 77 {300 + index:03d} {4000 + index:04d}"

        notes = NOTES[index % len(NOTES)] if index % 4 == 0 else ""

        database.create_employee(
            {
                "first_name": first_name,
                "last_name": last_name,
                "email": email,
                "phone": f"+94 7{index % 10} {200 + index:03d} {1000 + index:04d}",
                "gender": gender,
                "date_of_birth": date_of_birth,
                "address": (
                    f"{100 + index} {STREETS[index % len(STREETS)]}, "
                    f"{CITIES[index % len(CITIES)]}"
                ),
                "department_id": department_ids[department_code],
                "job_title": TITLES[department_code][
                    index % len(TITLES[department_code])
                ],
                "employment_type": _type_for(index),
                "hire_date": hire_date.isoformat(),
                "employment_status": _status_for(index),
                "emergency_contact": emergency_contact,
                "emergency_phone": emergency_phone,
                "notes": notes,
            },
            created_at=created_at,
        )
        employees_added += 1

    return {
        "departments_added": departments_added,
        "departments_skipped": len(DEPARTMENTS) - departments_added,
        "employees_added": employees_added,
        "employees_skipped": employees_skipped,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed the Employee Management System demo database."
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop all existing employees and departments, then reseed.",
    )
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        if args.reset:
            database.reset_database()
            print("Existing employee data was reset.\n")

        summary = seed_demo_data()
        stats = database.dashboard_stats()

        print("Demo data ready.")
        print(f"  Departments added : {summary['departments_added']}")
        print(f"  Departments skipped: {summary['departments_skipped']}")
        print(f"  Employees added   : {summary['employees_added']}")
        print(f"  Employees skipped : {summary['employees_skipped']}")
        print()
        print("Current workforce summary")
        print(f"  Total employees   : {stats['total_employees']}")
        print(f"  Active            : {stats['active_count']}")
        print(f"  On leave          : {stats['on_leave_count']}")
        print(f"  Inactive          : {stats['inactive_count']}")
        print(f"  Departments       : {stats['total_departments']}")
        print(f"  New hires (30d)   : {stats['recent_hire_count']}")


if __name__ == "__main__":
    main()
