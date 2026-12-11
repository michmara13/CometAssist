"""Oracles: P2 FR-01–05, UC-01 A2, UC-03, QR-02/04; form limits and CSRF in README."""
import pytest

from cometassist import create_app
from cometassist.datastore import get_db


@pytest.fixture
def submit(client, sign_in):
    sign_in("stu001")
    client.get("/tickets/new")

    def send(**changes):
        with client.session_transaction() as session:
            token = session["ticket_csrf_token"]
        data = {"title": "Cannot connect", "description": "Wi-Fi drops in the library.",
                "category_id": "2", "csrf_token": token}
        data.update(changes)
        return client.post("/tickets/new", data=data)
    return send


def saved_ticket(app, ticket_id=1):
    with app.app_context():
        return dict(get_db().execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone())


def staff_form(client, sign_in, path="/tickets/1", campus_id="stf102"):
    sign_in(campus_id)
    client.get(path)
    with client.session_transaction() as session:
        return session["ticket_csrf_token"]


def test_submission_saves_identity_routing_and_defaults(app, client, submit):
    response = submit(student_id="2", team_id="3", priority="High", status="Resolved")
    assert response.status_code == 302
    assert response.headers["Location"] == "/tickets/1"
    ticket = saved_ticket(app)
    assert (ticket["title"], ticket["description"], ticket["category_id"]) == (
        "Cannot connect", "Wi-Fi drops in the library.", 2)
    assert (ticket["student_id"], ticket["team_id"], ticket["priority"], ticket["status"]) == (1, 2, "Normal", "Open")
    assert ticket["escalated"] == 0
    assert ticket["submitted_at"].endswith("+00:00")
    page = client.get(response.headers["Location"]).data
    for text in (b"submitted successfully", b"Request #1", b"Open", b"Normal priority", b"Network Services", b"Alex Rivera", b"stu001"):
        assert text in page


def test_two_submissions_get_distinct_ids(app, submit):
    first = submit()
    second = submit(title="Another issue")
    assert first.headers["Location"] != second.headers["Location"]
    assert saved_ticket(app, 1)["status"] == saved_ticket(app, 2)["status"] == "Open"


@pytest.mark.parametrize("field,value,message", [
    ("title", "", b"Title is required"),
    ("title", "  \n ", b"Title is required"),
    ("description", "", b"Description is required"),
    ("description", " \n ", b"Description is required"),
    ("category_id", "", b"Choose an available category"),
    ("category_id", "999", b"Choose an available category"),
    ("category_id", "2 OR 1=1", b"Choose an available category"),
    ("category_id", "9" * 100, b"Choose an available category"),
    ("title", "x" * 201, b"200 characters or fewer"),
    ("description", "x" * 10001, b"10,000 characters or fewer"),
])
def test_invalid_fields_are_rejected_and_values_kept(app, client, submit, field, value, message):
    response = submit(**{field: value})
    assert response.status_code == 400
    assert message in response.data
    assert (value.strip().encode() if field != "category_id" else b"Cannot connect") in response.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 0


def test_field_length_boundaries_and_multiline_text_round_trip(app, client, submit):
    response = submit(title="x" * 200, description="x" * 9998 + "\ny")
    assert response.status_code == 302
    assert saved_ticket(app)["description"] == "x" * 9998 + "\ny"
    assert b"x\ny" in client.get("/tickets/1").data


def test_category_routing_uses_current_configuration(app, submit):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE categories SET tier1_team_id = 1 WHERE id = 2")
        db.commit()
    assert submit().status_code == 302
    assert saved_ticket(app)["team_id"] == 1


def test_non_tier1_categories_cannot_be_submitted(app, client, submit):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE categories SET tier1_team_id = 3 WHERE id = 2")
        db.commit()
    assert b"Wi-Fi and network" not in client.get("/tickets/new").data
    assert submit().status_code == 400


def test_no_categories_shows_explanation_and_prevents_save(app, client, submit):
    with app.app_context():
        db = get_db()
        db.execute("DELETE FROM categories")
        db.commit()
    page = client.get("/tickets/new").data
    assert b"No request categories are available" in page
    assert b"disabled" in page
    assert submit().status_code == 400


def test_database_failure_keeps_entries_without_creating_ticket(app, submit):
    with app.app_context():
        db = get_db()
        db.execute("CREATE TRIGGER fail_insert BEFORE INSERT ON tickets BEGIN SELECT RAISE(ABORT, 'test failure'); END")
        db.commit()
    response = submit()
    assert response.status_code == 503
    assert b"could not be saved" in response.data
    assert b"Cannot connect" in response.data
    assert b"Wi-Fi drops in the library." in response.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 0


def test_student_only_sees_own_requests_after_signing_back_in(client, sign_in, submit):
    submit()
    client.post("/signout")
    sign_in("stu002")
    assert b"Cannot connect" not in client.get("/tickets/mine").data
    assert b"You have no requests yet" in client.get("/tickets/mine").data
    assert client.get("/tickets/1").status_code == 404
    sign_in("stu001")
    assert b"Cannot connect" in client.get("/tickets/mine").data
    assert b"Wi-Fi drops in the library." in client.get("/tickets/1").data


@pytest.mark.parametrize("user", ["stf101", "stf201", "adm001"])
def test_other_teams_and_admin_cannot_read_or_change_ticket(app, client, sign_in, submit, user):
    submit()
    sign_in(user)
    expected = 403 if user == "adm001" else 404
    assert client.get("/tickets/1").status_code == expected
    assert client.post("/tickets/1/status", data={"status": "In Progress"}).status_code == expected
    assert saved_ticket(app)["status"] == "Open"


@pytest.mark.parametrize("path", ["/tickets/new", "/tickets/mine", "/queue", "/tickets/1"])
def test_signed_out_cannot_read_ticket_pages(client, path):
    response = client.get(path)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/signin")


@pytest.mark.parametrize("path", ["/tickets/new", "/tickets/1/status"])
def test_signed_out_cannot_create_or_update(client, path):
    assert client.post(path, data={"status": "In Progress"}).status_code == 302


@pytest.mark.parametrize("user", ["stf101", "adm001"])
def test_only_students_can_submit(client, sign_in, user):
    sign_in(user)
    assert client.get("/tickets/new").status_code == 403
    assert client.post("/tickets/new", data={"title": "test"}).status_code == 403


def test_student_cannot_update_status(app, client, submit):
    submit()
    assert client.post("/tickets/1/status", data={"status": "In Progress"}).status_code == 403
    assert saved_ticket(app)["status"] == "Open"


def test_assigned_staff_can_review_and_resolve_and_student_sees_result(app, client, sign_in, submit):
    submit()
    token = staff_form(client, sign_in)
    assert b"1 active request" in client.get("/").data
    assert b"Cannot connect" in client.get("/queue").data
    for status in ("In Progress", "Resolved"):
        response = client.post("/tickets/1/status", data={"status": status, "csrf_token": token})
        assert response.status_code == 302
        assert saved_ticket(app)["status"] == status
        assert status.encode() in client.get("/tickets/1").data
    assert b"Cannot connect" not in client.get("/queue").data
    assert b"0 active requests" in client.get("/").data
    sign_in("stu001")
    assert b"Resolved" in client.get("/tickets/mine").data
    assert b"Resolved" in client.get("/tickets/1").data


@pytest.mark.parametrize("current,target", [
    ("Open", "Resolved"), ("Open", "Open"), ("Open", "Anything"),
    ("In Progress", "Open"), ("Resolved", "Open"), ("Resolved", "In Progress"),
])
def test_invalid_status_transitions_are_rejected(app, client, sign_in, submit, current, target):
    submit()
    with app.app_context():
        db = get_db()
        db.execute("UPDATE tickets SET status = ? WHERE id = 1", (current,))
        db.commit()
    token = staff_form(client, sign_in)
    response = client.post("/tickets/1/status", data={"status": target, "csrf_token": token})
    assert response.status_code == 400
    assert saved_ticket(app)["status"] == current


def test_queue_filters_team_and_resolved_and_orders_priority_then_age(app, client, sign_in, submit):
    for title, category in [("normal newest", "2"), ("high newest", "2"),
                            ("high oldest", "2"), ("normal oldest", "2"),
                            ("resolved hidden", "2"), ("other team hidden", "1")]:
        submit(title=title, category_id=category)
    with app.app_context():
        db = get_db()
        db.execute("UPDATE tickets SET submitted_at = '2026-12-01T00:00:00+00:00' WHERE id IN (3, 4)")
        db.execute("UPDATE tickets SET priority = 'High' WHERE id IN (2, 3)")
        db.execute("UPDATE tickets SET status = 'Resolved' WHERE id = 5")
        db.execute("UPDATE tickets SET status = 'In Progress' WHERE id = 4")
        db.commit()
    sign_in("stf102")
    page = client.get("/queue").data
    order = [page.index(title) for title in (b"high oldest", b"high newest", b"normal oldest", b"normal newest")]
    assert order == sorted(order)
    assert b"resolved hidden" not in page
    assert b"other team hidden" not in page
    assert b"Age:" in page
    assert b"4 active requests" in page


@pytest.mark.parametrize("token", ["", "wrong", "é"])
def test_mutations_require_csrf_token(app, client, sign_in, submit, token):
    assert submit(csrf_token=token).status_code == 400
    submit()
    staff_form(client, sign_in)
    assert client.post("/tickets/1/status", data={"status": "In Progress", "csrf_token": token}).status_code == 400
    assert saved_ticket(app)["status"] == "Open"


def test_ticket_text_is_escaped(client, submit):
    submit(title='<script>alert("title")</script>', description="<img src=x onerror=alert(1)>")
    for path in ("/tickets/mine", "/tickets/1"):
        page = client.get(path).data
        assert b"<script>" not in page
        assert b"&lt;script&gt;" in page
        assert b"<img src=x" not in page
    assert b"&lt;img" in client.get("/tickets/1").data


def test_25_requests_survive_app_restart(app, client, submit):
    for i in range(25):
        assert submit(title=f"Saved request {i:02}").status_code == 302
    with app.app_context():
        db = get_db()
        db.execute("UPDATE tickets SET status = 'In Progress' WHERE id % 3 = 0")
        db.execute("UPDATE tickets SET status = 'Resolved' WHERE id % 3 = 1")
        db.commit()
        before = [dict(row) for row in db.execute("SELECT * FROM tickets ORDER BY id")]
    restarted = create_app({"TESTING": True, "DATABASE": app.config["DATABASE"]})
    with restarted.app_context():
        after = [dict(row) for row in get_db().execute("SELECT * FROM tickets ORDER BY id")]
    assert before == after
    restarted_client = restarted.test_client()
    restarted_client.post("/signin", data={"campus_id": "stu001"})
    page = restarted_client.get("/tickets/mine").data
    for i in range(25):
        assert f"Saved request {i:02}".encode() in page
    assert page.index(b"Saved request 24") < page.index(b"Saved request 00")
    assert b"Resolved" in restarted_client.get("/tickets/1").data


def test_status_save_failure_does_not_change_saved_status(app, client, sign_in, submit):
    submit()
    token = staff_form(client, sign_in)
    with app.app_context():
        db = get_db()
        db.execute("CREATE TRIGGER fail_update BEFORE UPDATE ON tickets BEGIN SELECT RAISE(ABORT, 'test failure'); END")
        db.commit()
    response = client.post("/tickets/1/status", data={"status": "In Progress", "csrf_token": token}, follow_redirects=True)
    assert b"status could not be saved" in response.data
    assert saved_ticket(app)["status"] == "Open"


def test_team_change_during_status_update_does_not_modify_ticket(app, client, sign_in, submit, monkeypatch):
    from cometassist import tickets

    submit()
    token = staff_form(client, sign_in)
    original = tickets.get_visible_ticket

    def moved_ticket(ticket_id):
        ticket = original(ticket_id)
        db = get_db()
        db.execute("UPDATE tickets SET team_id = 3, priority = 'High' WHERE id = ?", (ticket_id,))
        db.commit()
        return ticket

    monkeypatch.setattr(tickets, "get_visible_ticket", moved_ticket)
    response = client.post("/tickets/1/status", data={"status": "In Progress", "csrf_token": token})
    assert response.status_code == 409
    assert saved_ticket(app)["team_id"] == 3
    assert saved_ticket(app)["status"] == "Open"
