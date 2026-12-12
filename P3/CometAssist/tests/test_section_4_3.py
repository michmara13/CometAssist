"""The 11 tests listed in P3 report section 4.3 (T1-T11).

Each oracle comes from the P2 requirement named in its docstring. Test data
(tickets, times) is set up directly in the database where the app has no
way to create it through a single call. Every form POST sends the session's
CSRF token, as the real forms do.
"""
import secrets
import time
from datetime import datetime, timedelta, timezone

from cometassist import create_app
from cometassist.datastore import get_db
from cometassist.escalation import escalate_overdue

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
TIER2_TEAM = 3          # seed.sql: 'Tier 2 Support'


def add_ticket(app, title="Printer", student=1, team=1, category=1,
               status="Open", priority="Normal", age=timedelta(hours=1)):
    with app.app_context():
        db = get_db()
        cur = db.execute(
            "INSERT INTO tickets (title, description, status, priority,"
            " category_id, student_id, team_id, submitted_at)"
            " VALUES (?, 'details', ?, ?, ?, ?, ?, ?)",
            (title, status, priority, category, student, team,
             (NOW - age).isoformat(timespec="seconds")),
        )
        db.commit()
        return cur.lastrowid


def ticket(app, ticket_id):
    with app.app_context():
        return dict(get_db().execute(
            "SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone())


def post(client, url, data=None):
    """POST like the real forms do: include the session's CSRF token, so a
    refusal can only come from the rule under test, not a missing token."""
    with client.session_transaction() as s:
        token = s.setdefault("csrf_token", secrets.token_urlsafe(32))
    return client.post(url, data=dict(data or {}, csrf_token=token))


def run_escalation(app):
    with app.app_context():
        escalate_overdue(NOW)


# ---- T1-T3: FR-06 escalation at the 24-hour limit (P2 3.1) -------------

def test_T1_ticket_below_threshold_stays_in_tier1(app):
    """FR-06: a ticket younger than the limit (23h59m of 24h) does not move."""
    tid = add_ticket(app, age=timedelta(hours=23, minutes=59))
    run_escalation(app)
    t = ticket(app, tid)
    assert (t["team_id"], t["priority"], t["escalated"]) == (1, "Normal", 0)


def test_T2_ticket_at_threshold_escalates(app):
    """FR-06: at exactly 24h the ticket moves to Tier 2, High, still Open."""
    tid = add_ticket(app, age=timedelta(hours=24))
    run_escalation(app)
    t = ticket(app, tid)
    assert (t["team_id"], t["priority"], t["status"], t["escalated"]) == \
        (TIER2_TEAM, "High", "Open", 1)


def test_T3_ticket_above_threshold_escalates(app):
    """FR-06: past the limit (24h01m) the ticket moves to Tier 2, High, Open."""
    tid = add_ticket(app, age=timedelta(hours=24, minutes=1))
    run_escalation(app)
    t = ticket(app, tid)
    assert (t["team_id"], t["priority"], t["status"], t["escalated"]) == \
        (TIER2_TEAM, "High", "Open", 1)


# ---- T4-T5: access rules ------------------------------------------------

def test_T4_student_cannot_see_another_students_ticket(app, client, sign_in):
    """FR-03 / QR-04 case 2: a student sees their own ticket; another
    student's tickets are hidden. Checking the owner first stops an empty
    page from passing as 'blocked'."""
    add_ticket(app, title="Alex laptop issue", student=1)
    sign_in("stu001")
    assert b"Alex laptop issue" in client.get("/tickets/mine").data
    post(client, "/signout")
    sign_in("stu002")
    assert b"Alex laptop issue" not in client.get("/tickets/mine").data


def test_T5_student_cannot_run_admin_operations(app, client, sign_in):
    """QR-04 case 3: a student's request to change admin settings is denied
    and nothing is saved."""
    sign_in("stu001")
    assert post(client, "/admin/escalation",
                {"time_limit_hours": "1", "tier2_team_id": "3"}).status_code == 403
    assert post(client, "/admin/categories",
                {"name": "Hacked", "tier1_team_id": "1"}).status_code == 403
    with app.app_context():
        db = get_db()
        assert db.execute("SELECT time_limit_hours FROM escalation_rule").fetchone()[0] == 24
        assert db.execute("SELECT COUNT(*) FROM categories WHERE name = 'Hacked'").fetchone()[0] == 0


# ---- T6-T7: ticket routing and lifecycle --------------------------------

def test_T6_new_ticket_goes_to_category_tier1_team(app, client, sign_in):
    """FR-02 (and FR-01): a ticket under 'Wi-Fi and network' (category 2) goes
    to that category's Tier 1 team, Network Services (team 2), Open, Normal."""
    sign_in("stu001")
    post(client, "/tickets/new", {
        "title": "No Wi-Fi in library", "description": "Cannot connect",
        "category_id": "2"})
    with app.app_context():
        row = get_db().execute(
            "SELECT team_id, status, priority FROM tickets WHERE title = ?",
            ("No Wi-Fi in library",)).fetchone()
    assert row is not None, "no ticket was saved"
    assert (row["team_id"], row["status"], row["priority"]) == (2, "Open", "Normal")


def test_T7_staff_moves_ticket_open_in_progress_resolved(app, client, sign_in):
    """FR-05 / UC-03 steps 2-8: the assigned staff member sees the ticket in
    the queue and moves it Open -> In Progress -> Resolved."""
    tid = add_ticket(app, title="Password reset", team=1)
    sign_in("stf101")
    assert b"Password reset" in client.get("/queue").data
    for new_status in ("In Progress", "Resolved"):
        post(client, f"/tickets/{tid}/status", {"status": new_status})
        assert ticket(app, tid)["status"] == new_status


# ---- T8: QR-01 performance ----------------------------------------------

def test_T8_lists_with_25_tickets_appear_within_10_seconds(app, client, sign_in):
    """QR-01: with 25 stored tickets, the student list and staff queue show
    the tickets within ten seconds."""
    for i in range(25):
        add_ticket(app, title=f"Load ticket {i:02d}", student=1, team=1)
    for user, page in (("stu001", "/tickets/mine"), ("stf101", "/queue")):
        sign_in(user)
        start = time.perf_counter()
        body = client.get(page).data
        assert time.perf_counter() - start < 10
        assert all(f"Load ticket {i:02d}".encode() in body for i in range(25))
        post(client, "/signout")


# ---- T9-T10: QR-03 ticket form at 360 and 1280 px ------------------------

def _ticket_form(client, sign_in):
    sign_in("stu001")
    return client.get("/tickets/new").data


def test_T9_ticket_form_has_all_fields_for_mobile_check(client, sign_in):
    """QR-03 (360 px): the form must show title, description, category and
    Submit. pytest checks the fields exist; the no-sideways-scrolling part
    needs a browser at 360 px and is checked by hand."""
    page = _ticket_form(client, sign_in)
    for field in (b'name="title"', b'name="description"', b'name="category_id"', b'type="submit"'):
        assert field in page


def test_T10_ticket_form_has_all_fields_for_desktop_check(client, sign_in):
    """QR-03 (1280 px): same fields; layout at 1280 px is checked by hand."""
    page = _ticket_form(client, sign_in)
    for field in (b'name="title"', b'name="description"', b'name="category_id"', b'type="submit"'):
        assert field in page


# ---- T11: QR-02 persistence ---------------------------------------------

def test_T11_25_tickets_and_a_setting_survive_restart(app):
    """QR-02: save 25 tickets with different statuses and a settings change,
    restart, and every saved value matches."""
    statuses = ["Open", "In Progress", "Resolved"]
    for i in range(25):
        add_ticket(app, title=f"Saved {i:02d}", status=statuses[i % 3])
    with app.app_context():
        db = get_db()
        db.execute("UPDATE escalation_rule SET time_limit_hours = 6")
        db.commit()
        before = [dict(r) for r in db.execute("SELECT * FROM tickets ORDER BY id")]
    restarted = create_app({"TESTING": True, "DATABASE": app.config["DATABASE"]})
    with restarted.app_context():
        db = get_db()
        after = [dict(r) for r in db.execute("SELECT * FROM tickets ORDER BY id")]
        assert db.execute("SELECT time_limit_hours FROM escalation_rule").fetchone()[0] == 6
    assert len(after) == 25 and after == before
