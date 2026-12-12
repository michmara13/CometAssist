
from cometassist.datastore import get_db


def create_ticket(app, title, student_id=1, team_id=1,
                  status="Open", priority="Normal",
                  submitted_at="2026-12-10T12:00:00+00:00"):

    with app.app_context():
        db = get_db()

        category_id = 2 if team_id == 2 else 1

        db.execute(
            """
            INSERT INTO tickets (
                title, description, category_id,
                student_id, team_id, status,
                priority, submitted_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                title, "Test description", category_id,
                student_id, team_id, status,
                priority, submitted_at
            )
        )

        db.commit()


def test_student_sees_own_tickets(app, client, sign_in):
    create_ticket(app, "MyAccountIssue", student_id=1)

    sign_in("stu001")

    response = client.get("/tickets/mine")

    assert response.status_code == 200
    assert b"MyAccountIssue" in response.data


def test_student_cannot_see_other_students_tickets(
        app, client, sign_in):

    create_ticket(app, "MyAccountIssue", student_id=1)
    create_ticket(app, "PrivateNetworkIssue", student_id=2)

    sign_in("stu001")

    response = client.get("/tickets/mine")

    assert b"MyAccountIssue" in response.data
    assert b"PrivateNetworkIssue" not in response.data


def test_staff_sees_only_assigned_team_tickets(
        app, client, sign_in):

    create_ticket(app, "AssignedTeamIssue", team_id=1)
    create_ticket(app, "OtherTeamIssue", team_id=2)

    sign_in("stf101")

    response = client.get("/queue")

    assert response.status_code == 200
    assert b"AssignedTeamIssue" in response.data
    assert b"OtherTeamIssue" not in response.data


def test_resolved_tickets_excluded_from_queue(
        app, client, sign_in):

    create_ticket(app, "ActiveIssue", status="Open")
    create_ticket(app, "CompletedIssue", status="Resolved")

    sign_in("stf101")

    response = client.get("/queue")

    assert b"ActiveIssue" in response.data
    assert b"CompletedIssue" not in response.data


def test_high_priority_appears_first(app, client, sign_in):
    create_ticket(app, "NormalPriorityIssue", priority="Normal")
    create_ticket(app, "HighPriorityIssue", priority="High")

    sign_in("stf101")

    response = client.get("/queue")

    assert b"NormalPriorityIssue" in response.data
    assert b"HighPriorityIssue" in response.data

    assert response.data.index(b"HighPriorityIssue") < \
           response.data.index(b"NormalPriorityIssue")


def test_oldest_ticket_appears_first(app, client, sign_in):
    create_ticket(
        app, "NewestIssue",
        submitted_at="2026-12-10T12:00:00+00:00"
    )

    create_ticket(
        app, "OldestIssue",
        submitted_at="2026-12-09T12:00:00+00:00"
    )

    sign_in("stf101")

    response = client.get("/queue")

    assert b"OldestIssue" in response.data
    assert b"NewestIssue" in response.data

    assert response.data.index(b"OldestIssue") < \
           response.data.index(b"NewestIssue")
