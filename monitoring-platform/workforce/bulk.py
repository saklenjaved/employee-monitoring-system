"""Invite many people at once from pasted text or a CSV file.

Columns, in order: email, name, role, team, department. Only the email is required.
Every row is checked with the same rules as the "New person" form.
"""
import csv

from django.db import IntegrityError

from accounts.models import Role

from . import services
from .forms import PersonCreateForm
from .models import Department, Team

MAX_ROWS = 100
COLUMNS = ("email", "name", "role", "team", "department")
ROLES = {"": Role.EMPLOYEE, "employee": Role.EMPLOYEE, "manager": Role.MANAGER}


def _delimiter(line):
    """A pasted spreadsheet row uses tabs, a CSV row uses commas: whichever comes first on this line."""
    tab, comma = line.find("\t"), line.find(",")
    return "\t" if tab != -1 and (comma == -1 or tab < comma) else ","


def read_rows(text):
    """The text as a list of rows. Raises ValueError when there is nothing usable or too much."""
    try:
        lines = [next(csv.reader([line], delimiter=_delimiter(line)), []) for line in text.splitlines()]
    except csv.Error:
        raise ValueError("The text could not be read as CSV.")
    lines = [[cell.strip() for cell in line] for line in lines]
    lines = [line for line in lines if any(line)]
    if lines and lines[0][0].lower() == "email":
        lines = lines[1:]
    if not lines:
        raise ValueError("Add at least one email address.")
    if len(lines) > MAX_ROWS:
        raise ValueError(f"Invite at most {MAX_ROWS} people at a time. This list has {len(lines)}.")
    return [dict(zip(COLUMNS, line + [""] * len(COLUMNS))) for line in lines]


def check_rows(organization, rows):
    """Check every row. Each result has the row's values and a list of errors (empty when it can be invited)."""
    teams = {team.name.lower(): team for team in Team.objects.filter(organization=organization)}
    departments = {item.name.lower(): item for item in Department.objects.filter(organization=organization)}
    seen = set()
    results = []
    for number, row in enumerate(rows, start=1):
        errors = []
        email = row["email"].lower()
        # With only an email, the part before "@" is the name. The person can change it later.
        name = row["name"] or email.split("@")[0]
        role = ROLES.get(row["role"].lower())
        if role is None:
            errors.append("Role must be Employee or Manager.")
        team = teams.get(row["team"].lower())
        if row["team"] and team is None:
            errors.append(f"There is no team called “{row['team']}”.")
        department = departments.get(row["department"].lower())
        if row["department"] and department is None:
            errors.append(f"There is no department called “{row['department']}”.")
        form = PersonCreateForm(
            organization, {"email": email, "full_name": name, "role": role or Role.EMPLOYEE, "employee_code": ""}
        )
        if not form.is_valid():
            for field, messages in form.errors.items():
                errors.extend(f"{'Name' if field == 'full_name' else 'Email'}: {message}" for message in messages)
        if email and email in seen:
            errors.append("This email is in the list twice.")
        seen.add(email)
        results.append(
            {
                "number": number,
                "email": email,
                "name": name,
                "role": role,
                "role_label": role.label if role else row["role"],
                "team": team,
                "department": department,
                "errors": errors,
            }
        )
    return results


def invite_rows(actor, organization, results, request):
    """Invite every row without errors. Returns (invited, refused, not_emailed).

    Each person is invited in their own transaction, so one bad row never undoes the others.
    """
    invited, refused, not_emailed = [], [], []
    for row in results:
        if row["errors"]:
            refused.append(row)
            continue
        try:
            _, email_sent = services.create_person(
                actor,
                organization,
                row["email"],
                row["name"],
                row["role"],
                "",
                row["department"],
                request,
                team=row["team"],
            )
        except (ValueError, IntegrityError):
            row["errors"] = ["This person could not be invited. Check that they are not already added."]
            refused.append(row)
            continue
        invited.append(row)
        if not email_sent:
            not_emailed.append(row)
    return invited, refused, not_emailed
