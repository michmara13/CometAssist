"""Oracles: P2 3.1 (escalation rules), FR-06, UC-04 postconditions, QAS-04, ADR-03."""
from datetime import datetime, timedelta, timezone
import time

import pytest

from cometassist import escalation
from cometassist.datastore import get_db
from cometassist.escalation import escalate_overdue, start_scheduler

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)


def add_ticket(app, age=timedelta(hours=25), submitted_at=None, **columns):
    """Insert a ticket for stu001 in Account and login (team 1) and return its id."""
    row = {"title": "Old request", "description": "Waiting", "category_id": 1,
           "student_id": 1, "team_id": 1,
           "submitted_at": submitted_at or (NOW - age).isoformat(timespec="seconds")}
    row.update(columns)
    with app.app_context():
        db = get_db()
        result = db.execute(
            f"INSERT INTO tickets ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
            tuple(row.values()),
        )
        db.commit()
        return result.lastrowid


def ticket(app, ticket_id):
    with app.app_context():
        return dict(get_db().execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone())


def run(app, now=NOW):
    with app.app_context():
        return escalate_overdue(now)


def sql(app, statement):
    with app.app_context():
        db = get_db()
        db.execute(statement)
        db.commit()


# ---- Which tickets escalate (P2 3.1, FR-06) ----------------------------

def test_overdue_ticket_moves_to_tier2_at_high_priority_and_stays_open(app):
    ticket_id = add_ticket(app)
    assert run(app) == 1
    saved = ticket(app, ticket_id)
    assert (saved["team_id"], saved["priority"], saved["status"], saved["escalated"]) == (3, "High", "Open", 1)
    assert (saved["title"], saved["category_id"], saved["student_id"]) == ("Old request", 1, 1)


def test_boundary_is_exactly_the_time_limit(app):
    at_limit = add_ticket(app, age=timedelta(hours=24))
    one_second_short = add_ticket(app, age=timedelta(hours=24) - timedelta(seconds=1))
    assert run(app) == 1
    assert ticket(app, at_limit)["escalated"] == 1
    assert ticket(app, one_second_short)["escalated"] == 0


@pytest.mark.parametrize("columns", [
    {"status": "In Progress"}, {"status": "Resolved"}, {"priority": "High"},
    {"escalated": 1}, {"team_id": 3},
])
def test_ineligible_tickets_are_left_alone(app, columns):
    ticket_id = add_ticket(app, age=timedelta(days=10), **columns)
    before = ticket(app, ticket_id)
    assert run(app) == 0
    assert ticket(app, ticket_id) == before


def test_each_ticket_escalates_only_once(app):
    ticket_id = add_ticket(app)
    assert run(app) == 1
    sql(app, "UPDATE escalation_rule SET tier2_team_id = 3")
    assert run(app, NOW + timedelta(days=30)) == 0
    assert ticket(app, ticket_id)["escalated"] == 1


def test_changed_limit_applies_to_tickets_already_waiting(app):
    # UC-04 postcondition: tickets older than the new limit escalate.
    ticket_id = add_ticket(app, age=timedelta(hours=2))
    assert run(app) == 0
    sql(app, "UPDATE escalation_rule SET time_limit_hours = 1")
    assert run(app) == 1
    assert ticket(app, ticket_id)["team_id"] == 3


def test_changed_tier2_team_is_used(app):
    sql(app, "INSERT INTO support_teams (name, tier) VALUES ('Senior Support', 2)")
    sql(app, "UPDATE escalation_rule SET tier2_team_id = 4")
    ticket_id = add_ticket(app)
    assert run(app) == 1
    assert ticket(app, ticket_id)["team_id"] == 4


def test_tickets_from_every_tier1_team_escalate_together(app):
    first = add_ticket(app, team_id=1)
    second = add_ticket(app, team_id=2, category_id=2)
    recent = add_ticket(app, age=timedelta(hours=1))
    assert run(app) == 2
    assert [ticket(app, i)["escalated"] for i in (first, second, recent)] == [1, 1, 0]


def test_timestamps_with_other_offsets_compare_as_times(app):
    # 2026-12-09T07:30-05:00 is 12:30 UTC, 23.5 hours before NOW: not yet due.
    not_due = add_ticket(app, submitted_at="2026-12-09T07:30:00-05:00")
    # 2026-12-09T13:00+02:00 is 11:00 UTC, 25 hours before NOW: due.
    due = add_ticket(app, submitted_at="2026-12-09T13:00:00+02:00")
    assert run(app) == 1
    assert ticket(app, due)["escalated"] == 1
    assert ticket(app, not_due)["escalated"] == 0


def test_naive_now_is_treated_as_utc(app):
    ticket_id = add_ticket(app)
    assert run(app, NOW.replace(tzinfo=None)) == 1
    assert ticket(app, ticket_id)["escalated"] == 1


def test_no_rule_or_non_tier2_destination_escalates_nothing(app):
    ticket_id = add_ticket(app)
    sql(app, "UPDATE escalation_rule SET tier2_team_id = 2")
    assert run(app) == 0
    sql(app, "DELETE FROM escalation_rule")
    assert run(app) == 0
    assert ticket(app, ticket_id)["team_id"] == 1


def test_empty_database(app):
    assert run(app) == 0


# ---- What people see after escalation ----------------------------------

def test_escalated_ticket_moves_between_queues_and_student_is_told(app, client, sign_in):
    ticket_id = add_ticket(app, title="Escalate me")
    add_ticket(app, age=timedelta(hours=1), team_id=3, title="Tier 2 normal")
    run(app)

    sign_in("stf101")
    assert b"Escalate me" not in client.get("/queue").data
    assert client.get(f"/tickets/{ticket_id}").status_code == 404

    sign_in("stf201")
    page = client.get("/queue").data
    assert page.index(b"Escalate me") < page.index(b"Tier 2 normal")  # High priority first
    assert b"Escalated" in page

    sign_in("stu001")
    page = client.get(f"/tickets/{ticket_id}").data
    assert b"escalated automatically to Tier 2 Support" in page
    assert b"High priority" in page


def test_staff_status_change_racing_escalation_is_refused(app, client, sign_in, monkeypatch):
    from cometassist import tickets

    ticket_id = add_ticket(app)
    sign_in("stf101")
    client.get(f"/tickets/{ticket_id}")
    with client.session_transaction() as session:
        token = session["csrf_token"]
    original = tickets.get_visible_ticket

    def escalate_after_read(ticket_id):
        found = original(ticket_id)
        escalate_overdue(NOW)
        return found

    monkeypatch.setattr(tickets, "get_visible_ticket", escalate_after_read)
    response = client.post(f"/tickets/{ticket_id}/status",
                           data={"status": "In Progress", "csrf_token": token})
    assert response.status_code == 409
    assert ticket(app, ticket_id)["status"] == "Open"
    assert ticket(app, ticket_id)["team_id"] == 3


# ---- Background job (ADR-03, QAS-04) -----------------------------------

def wait_for(condition, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.02)
    return False


def test_scheduler_does_not_start_in_tests(app):
    assert "escalation_stop" not in app.extensions


def test_default_interval_is_within_five_minutes():
    assert escalation.DEFAULT_INTERVAL_SECONDS <= 300


def test_background_job_escalates_without_a_request(app):
    ticket_id = add_ticket(app, age=timedelta(days=400))  # overdue relative to real time
    app.config["ESCALATION_INTERVAL_SECONDS"] = 0.05
    stop = start_scheduler(app)
    try:
        assert start_scheduler(app) is stop  # only one job per app
        assert wait_for(lambda: ticket(app, ticket_id)["escalated"] == 1)
    finally:
        stop.set()


def test_background_job_keeps_running_after_a_failure(app, monkeypatch):
    real = escalation.escalate_overdue
    calls = []

    def flaky(now):
        calls.append(now)
        if len(calls) == 1:
            raise RuntimeError("database briefly unavailable")
        return real(now)

    monkeypatch.setattr(escalation, "escalate_overdue", flaky)
    ticket_id = add_ticket(app, age=timedelta(days=400))
    app.config["ESCALATION_INTERVAL_SECONDS"] = 0.05
    stop = start_scheduler(app)
    try:
        assert wait_for(lambda: ticket(app, ticket_id)["escalated"] == 1)
        assert len(calls) >= 2
    finally:
        stop.set()


def test_escalate_command_runs_once(app):
    ticket_id = add_ticket(app, age=timedelta(days=400))
    result = app.test_cli_runner().invoke(args=["escalate"])
    assert "Escalated 1 overdue request(s)." in result.output
    assert ticket(app, ticket_id)["escalated"] == 1
