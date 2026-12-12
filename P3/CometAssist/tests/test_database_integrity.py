
import sqlite3
import pytest

from cometassist.datastore import get_db


def insert_ticket(status="Open", priority="Normal", team_id=1):
    db = get_db()

    db.execute(
        """
        INSERT INTO tickets (
            title, description, category_id,
            student_id, team_id, submitted_at,
            status, priority
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "Test ticket", "Testing database integrity",
            1, 1, team_id, "2026-12-10T12:00:00+00:00",
            status, priority
        )
    )

    db.commit()


def test_invalid_ticket_status(app):
    with app.app_context():
        with pytest.raises(sqlite3.IntegrityError):
            insert_ticket(status="Invalid")


def test_invalid_ticket_priority(app):
    with app.app_context():
        with pytest.raises(sqlite3.IntegrityError):
            insert_ticket(priority="Invalid")


def test_invalid_support_team(app):
    with app.app_context():
        with pytest.raises(sqlite3.IntegrityError):
            insert_ticket(team_id=999)


def test_negative_escalation_limit(app):
    with app.app_context():
        db = get_db()

        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "UPDATE escalation_rule SET time_limit_hours = -1"
            )


def test_zero_escalation_limit(app):
    with app.app_context():
        db = get_db()

        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "UPDATE escalation_rule SET time_limit_hours = 0"
            )
