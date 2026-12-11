
from datetime import datetime, timedelta, timezone

from cometassist.datastore import get_db
from cometassist.escalation import escalate_overdue


NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)


def create_ticket(hours_old, status="Open",
                  priority="Normal", team=1, escalated=0):

    db = get_db()
    submitted_at = NOW - timedelta(hours=hours_old)

    result = db.execute(
        """
        INSERT INTO tickets (
            title, description, category_id,
            student_id, team_id, submitted_at,
            status, priority, escalated
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        ("Test ticket", "Testing escalation", 1,
         1, team, submitted_at.isoformat(),
         status, priority, escalated)
    )

    db.commit()
    return result.lastrowid


def get_ticket(ticket_id):
    return get_db().execute(
        "SELECT * FROM tickets WHERE id = ?",
        (ticket_id,)
    ).fetchone()


def test_overdue_ticket_escalates(app):
    with app.app_context():
        ticket_id = create_ticket(25)

        assert escalate_overdue(NOW) == 1

        ticket = get_ticket(ticket_id)

        assert ticket["priority"] == "High"
        assert ticket["team_id"] == 3
        assert ticket["escalated"] == 1
        assert ticket["status"] == "Open"


def test_ticket_at_exact_limit(app):
    with app.app_context():
        ticket_id = create_ticket(24)

        assert escalate_overdue(NOW) == 1
        assert get_ticket(ticket_id)["escalated"] == 1


def test_recent_ticket_does_not_escalate(app):
    with app.app_context():
        ticket_id = create_ticket(23)

        assert escalate_overdue(NOW) == 0
        assert get_ticket(ticket_id)["priority"] == "Normal"
        assert get_ticket(ticket_id)["team_id"] == 1


def test_in_progress_ticket_does_not_escalate(app):
    with app.app_context():
        ticket_id = create_ticket(30, status="In Progress")

        assert escalate_overdue(NOW) == 0
        assert get_ticket(ticket_id)["escalated"] == 0


def test_resolved_ticket_does_not_escalate(app):
    with app.app_context():
        ticket_id = create_ticket(30, status="Resolved")

        assert escalate_overdue(NOW) == 0
        assert get_ticket(ticket_id)["escalated"] == 0


def test_high_priority_ticket_does_not_escalate(app):
    with app.app_context():
        ticket_id = create_ticket(30, priority="High")

        assert escalate_overdue(NOW) == 0
        assert get_ticket(ticket_id)["team_id"] == 1


def test_already_escalated_ticket_is_ignored(app):
    with app.app_context():
        ticket_id = create_ticket(30, escalated=1)

        assert escalate_overdue(NOW) == 0
        assert get_ticket(ticket_id)["team_id"] == 1


def test_tier_two_ticket_does_not_escalate(app):
    with app.app_context():
        ticket_id = create_ticket(30, team=3)

        assert escalate_overdue(NOW) == 0
        assert get_ticket(ticket_id)["escalated"] == 0


def test_ticket_escalates_only_once(app):
    with app.app_context():
        ticket_id = create_ticket(25)

        assert escalate_overdue(NOW) == 1
        assert escalate_overdue(NOW) == 0

        assert get_ticket(ticket_id)["escalated"] == 1


def test_changed_time_limit(app):
    with app.app_context():
        ticket_id = create_ticket(2)

        assert escalate_overdue(NOW) == 0

        db = get_db()
        db.execute(
            "UPDATE escalation_rule SET time_limit_hours = 1"
        )
        db.commit()

        assert escalate_overdue(NOW) == 1
        assert get_ticket(ticket_id)["team_id"] == 3


def test_multiple_overdue_tickets(app):
    with app.app_context():
        first = create_ticket(25)
        second = create_ticket(30)
        recent = create_ticket(10)

        assert escalate_overdue(NOW) == 2

        assert get_ticket(first)["escalated"] == 1
        assert get_ticket(second)["escalated"] == 1
        assert get_ticket(recent)["escalated"] == 0


def test_empty_database(app):
    with app.app_context():
        assert escalate_overdue(NOW) == 0
