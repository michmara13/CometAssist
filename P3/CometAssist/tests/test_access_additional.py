
from cometassist.datastore import get_db


def test_staff_cannot_access_admin_settings(client, sign_in):
    sign_in("stf101")

    assert client.get("/admin/categories").status_code == 403
    assert client.get("/admin/escalation").status_code == 403


def test_staff_cannot_access_student_pages(client, sign_in):
    sign_in("stf101")

    assert client.get("/tickets/new").status_code == 403
    assert client.get("/tickets/mine").status_code == 403


def test_admin_cannot_access_staff_queue(client, sign_in):
    sign_in("adm001")

    assert client.get("/queue").status_code == 403


def test_signed_out_user_cannot_access_student_pages(client):
    response = client.get("/tickets/new")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/signin")

    response = client.get("/tickets/mine")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/signin")


def test_student_cannot_modify_escalation_settings(app, client, sign_in):
    sign_in("stu001")

    response = client.post(
        "/admin/escalation",
        data={"time_limit_hours": 1, "tier2_team_id": 3}
    )

    assert response.status_code == 403

    with app.app_context():
        rule = get_db().execute(
            "SELECT time_limit_hours FROM escalation_rule"
        ).fetchone()

        assert rule["time_limit_hours"] == 24
