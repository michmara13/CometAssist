"""Skeleton checks for Authentication and Access Control.

Oracle sources: QR-04 (access rules in P2 section 3.1) and CON-01.
"""


def test_signed_out_user_is_sent_to_sign_in(client):
    # QR-04 case 1: a signed-out user gets no protected page.
    response = client.get("/queue")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/signin")


def test_sign_in_page_is_labeled_as_simulation(client):
    # CON-01: the simulation must be clearly labeled.
    assert b"Simulated campus sign-in" in client.get("/signin").data


def test_unknown_user_cannot_sign_in(client):
    # P2 3.1: "Users who aren't signed in shouldn't have access to tickets or
    # configuration settings." QR-04: such requests are blocked 100% of the time.
    # A failed sign-in must leave the user signed out, so both a ticket page and
    # a configuration page still send them to sign-in.
    client.post("/signin", data={"campus_id": "nobody"})
    for protected in ("/tickets/mine", "/admin/escalation"):
        response = client.get(protected)
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/signin")


def test_student_cannot_open_staff_queue(client, sign_in):
    sign_in("stu001")
    assert client.get("/queue").status_code == 403


def test_student_cannot_open_admin_settings(client, sign_in):
    # QR-04 case 3.
    sign_in("stu001")
    assert client.get("/admin/escalation").status_code == 403


def test_staff_home_shows_their_team(client, sign_in):
    # UC-03 step (0): "The system shows the staff member's team name".
    # Test input (seed data): stf101 is on Accounts and Access, stf102 on
    # Network Services. Each must see their own team and not the other one.
    sign_in("stf101")
    page = client.get("/").data
    assert b"Accounts and Access" in page
    assert b"Network Services" not in page

    client.post("/signout")
    sign_in("stf102")
    page = client.get("/").data
    assert b"Network Services" in page
    assert b"Accounts and Access" not in page


def test_sign_out_ends_the_session(client, sign_in):
    sign_in("adm001")
    client.post("/signout")
    assert client.get("/").status_code == 302


def test_pages_refuse_framing_and_set_samesite_cookie(client, sign_in):
    response = sign_in("stu001")
    assert "SameSite=Lax" in response.headers["Set-Cookie"]
    page = client.get("/")
    assert page.headers["X-Frame-Options"] == "DENY"
    assert page.headers["X-Content-Type-Options"] == "nosniff"
