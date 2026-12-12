"""Oracles: P2 FR-07 and FR-08 acceptance criteria, UC-04 (main flow, 2a, 5a), QR-02, QR-04."""
import pytest

from cometassist import create_app
from cometassist.datastore import get_db


@pytest.fixture
def admin(client, sign_in):
    """Signed in as the administrator; admin.post(path, **fields) sends a valid form."""
    sign_in("adm001")
    client.get("/admin/categories")

    class Admin:
        @staticmethod
        def post(path, **fields):
            with client.session_transaction() as session:
                fields.setdefault("csrf_token", session["csrf_token"])
            return client.post(path, data=fields)
    return Admin


def query(app, sql, *args):
    with app.app_context():
        return get_db().execute(sql, args).fetchall()


def rule(app):
    return dict(query(app, "SELECT * FROM escalation_rule")[0])


def category(app, category_id):
    return dict(query(app, "SELECT * FROM categories WHERE id = ?", category_id)[0])


# ---- FR-07 categories --------------------------------------------------

def test_categories_page_lists_categories_and_tier1_teams_only(client, admin):
    page = client.get("/admin/categories").data
    for text in (b"Account and login", b"Wi-Fi and network", b"Accounts and Access", b"Network Services"):
        assert text in page
    assert b'<option value="3"' not in page  # Tier 2 Support is not offered


def test_admin_adds_category_and_students_can_route_to_it(app, client, sign_in, admin):
    response = admin.post("/admin/categories", name="  Printing  ", tier1_team_id="2")
    assert response.status_code == 302
    assert b"Printing" in client.get("/admin/categories").data
    (new,) = query(app, "SELECT * FROM categories WHERE name = 'Printing'")
    assert new["tier1_team_id"] == 2

    sign_in("stu001")
    assert b"Printing" in client.get("/tickets/new").data
    with client.session_transaction() as session:
        token = session["csrf_token"]
    client.post("/tickets/new", data={"title": "Printer", "description": "Jammed",
                                      "category_id": str(new["id"]), "csrf_token": token})
    assert query(app, "SELECT team_id FROM tickets")[0]["team_id"] == 2


def test_admin_edits_category_name_and_team(app, client, admin):
    page = client.get("/admin/categories?edit=1").data
    assert b"Edit \xe2\x80\x9cAccount and login\xe2\x80\x9d" in page
    assert b'value="Account and login"' in page
    response = admin.post("/admin/categories", category_id="1", name="Accounts", tier1_team_id="2")
    assert response.status_code == 302
    assert category(app, 1) == {"id": 1, "name": "Accounts", "tier1_team_id": 2}
    assert len(query(app, "SELECT * FROM categories")) == 4


def test_editing_keeps_the_same_name_allowed(app, admin):
    assert admin.post("/admin/categories", category_id="1", name="Account and login",
                      tier1_team_id="2").status_code == 302
    assert category(app, 1)["tier1_team_id"] == 2


def test_existing_tickets_keep_their_team_after_category_change(app, admin):
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO tickets (title, description, category_id, student_id, team_id, submitted_at)"
                   " VALUES ('t', 'd', 1, 1, 1, '2026-12-01T00:00:00+00:00')")
        db.commit()
    admin.post("/admin/categories", category_id="1", name="Account and login", tier1_team_id="2")
    assert query(app, "SELECT team_id FROM tickets")[0]["team_id"] == 1


@pytest.mark.parametrize("fields,message", [
    ({"name": "", "tier1_team_id": "1"}, b"Category name is required"),
    ({"name": "   ", "tier1_team_id": "1"}, b"Category name is required"),
    ({"name": "x" * 101, "tier1_team_id": "1"}, b"100 characters or fewer"),
    ({"name": "Printing", "tier1_team_id": ""}, b"Choose a Tier 1 support team"),
    ({"name": "Printing", "tier1_team_id": "3"}, b"Choose a Tier 1 support team"),
    ({"name": "Printing", "tier1_team_id": "999"}, b"Choose a Tier 1 support team"),
    ({"name": "Printing", "tier1_team_id": "1 OR 1=1"}, b"Choose a Tier 1 support team"),
    ({"name": "software", "tier1_team_id": "1"}, b"Another category already has this name"),
    ({"category_id": "999", "name": "Printing", "tier1_team_id": "1"}, b"no longer exists"),
])
def test_invalid_category_is_not_saved(app, admin, fields, message):
    before = query(app, "SELECT * FROM categories ORDER BY id")
    response = admin.post("/admin/categories", **fields)
    assert response.status_code == 400
    assert message in response.data
    assert query(app, "SELECT * FROM categories ORDER BY id") == before


def test_renaming_into_another_categorys_name_is_rejected(app, admin):
    response = admin.post("/admin/categories", category_id="1", name="Software", tier1_team_id="1")
    assert response.status_code == 400
    assert category(app, 1)["name"] == "Account and login"


def test_category_with_non_tier1_team_is_flagged_for_repair(app, client, admin):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE categories SET tier1_team_id = 3 WHERE id = 2")
        db.commit()
    assert b"Not a Tier 1 team" in client.get("/admin/categories").data
    assert admin.post("/admin/categories", category_id="2", name="Wi-Fi and network",
                      tier1_team_id="2").status_code == 302
    assert category(app, 2)["tier1_team_id"] == 2


def test_category_save_failure_keeps_entries(app, admin):
    with app.app_context():
        db = get_db()
        db.execute("CREATE TRIGGER fail BEFORE INSERT ON categories BEGIN SELECT RAISE(ABORT, 'x'); END")
        db.commit()
    response = admin.post("/admin/categories", name="Printing", tier1_team_id="1")
    assert response.status_code == 503
    assert b"could not be saved" in response.data
    assert b'value="Printing"' in response.data


def test_category_text_is_escaped(client, admin):
    admin.post("/admin/categories", name="<script>x</script>", tier1_team_id="1")
    page = client.get("/admin/categories").data
    assert b"<script>x" not in page
    assert b"&lt;script&gt;" in page


# ---- FR-08 / UC-04 escalation ------------------------------------------

def test_escalation_page_shows_current_rule_and_tier2_teams_only(client, admin):
    page = client.get("/admin/escalation").data
    assert b"24 hours" in page
    assert b"Tier 2 Support" in page
    assert b'value="24"' in page
    assert b'<option value="1"' not in page  # Tier 1 teams are not offered


def test_admin_saves_rule_and_sees_confirmation(app, client, admin):
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO support_teams (name, tier) VALUES ('Senior Support', 2)")
        db.commit()
    response = admin.post("/admin/escalation", time_limit_hours="1", tier2_team_id="4")
    assert response.status_code == 302
    assert rule(app) == {"id": 1, "time_limit_hours": 1, "tier2_team_id": 4}
    page = client.get(response.headers["Location"]).data
    assert b"Senior Support after 1 hour." in page
    assert b"applies to all open Tier 1 requests" in page


@pytest.mark.parametrize("hours,message", [
    ("", b"Enter a time limit"),
    ("0", b"whole number of hours, 1 or more"),
    ("-5", b"whole number of hours, 1 or more"),
    ("1.5", b"whole number of hours, 1 or more"),
    ("abc", b"whole number of hours, 1 or more"),
    ("1e3", b"whole number of hours, 1 or more"),
    ("\xd9\xa3", b"whole number of hours, 1 or more"),  # Arabic-Indic digit three
    ("8761", b"8,760 hours or fewer"),
])
def test_invalid_hours_keep_previous_rule(app, admin, hours, message):
    response = admin.post("/admin/escalation", time_limit_hours=hours, tier2_team_id="3")
    assert response.status_code == 400
    assert message in response.data
    assert rule(app)["time_limit_hours"] == 24


@pytest.mark.parametrize("team", ["", "1", "2", "999"])
def test_missing_or_tier1_team_keeps_previous_rule(app, admin, team):
    response = admin.post("/admin/escalation", time_limit_hours="12", tier2_team_id=team)
    assert response.status_code == 400
    assert b"Choose a Tier 2 support team" in response.data
    assert rule(app) == {"id": 1, "time_limit_hours": 24, "tier2_team_id": 3}


def test_escalation_save_failure_keeps_previous_rule(app, admin):
    with app.app_context():
        db = get_db()
        db.execute("CREATE TRIGGER fail BEFORE UPDATE ON escalation_rule BEGIN SELECT RAISE(ABORT, 'x'); END")
        db.commit()
    response = admin.post("/admin/escalation", time_limit_hours="6", tier2_team_id="3")
    assert response.status_code == 503
    assert b"previous rule is still in effect" in response.data
    assert rule(app)["time_limit_hours"] == 24


def test_rule_survives_sign_out_and_restart(app, client, sign_in, admin):
    admin.post("/admin/escalation", time_limit_hours="6", tier2_team_id="3")
    admin.post("/admin/categories", category_id="1", name="Account and login", tier1_team_id="2")
    client.post("/signout")
    restarted = create_app({"TESTING": True, "DATABASE": app.config["DATABASE"]})
    restarted_client = restarted.test_client()
    restarted_client.post("/signin", data={"campus_id": "adm001"})
    assert b"6 hours" in restarted_client.get("/admin/escalation").data
    assert category(restarted, 1)["tier1_team_id"] == 2


# ---- Access (QR-04) and CSRF -------------------------------------------

@pytest.mark.parametrize("path", ["/admin/categories", "/admin/escalation"])
@pytest.mark.parametrize("user", ["stu001", "stf101", "stf201"])
def test_only_admins_can_open_or_change_settings(app, client, sign_in, path, user):
    sign_in(user)
    assert client.get(path).status_code == 403
    assert client.post(path, data={"name": "x", "tier1_team_id": "1",
                                   "time_limit_hours": "1", "tier2_team_id": "3"}).status_code == 403
    assert rule(app)["time_limit_hours"] == 24
    assert len(query(app, "SELECT * FROM categories")) == 4


@pytest.mark.parametrize("token", ["", "wrong"])
def test_settings_changes_require_csrf_token(app, admin, token):
    assert admin.post("/admin/escalation", time_limit_hours="6", tier2_team_id="3",
                      csrf_token=token).status_code == 400
    assert admin.post("/admin/categories", name="Printing", tier1_team_id="1",
                      csrf_token=token).status_code == 400
    assert rule(app)["time_limit_hours"] == 24
    assert len(query(app, "SELECT * FROM categories")) == 4


def test_missing_rule_row_is_recreated_on_save(app, client, admin):
    with app.app_context():
        db = get_db()
        db.execute("DELETE FROM escalation_rule")
        db.commit()
    assert b"No escalation rule is saved yet" in client.get("/admin/escalation").data
    assert admin.post("/admin/escalation", time_limit_hours="5", tier2_team_id="3").status_code == 302
    assert rule(app) == {"id": 1, "time_limit_hours": 5, "tier2_team_id": 3}
