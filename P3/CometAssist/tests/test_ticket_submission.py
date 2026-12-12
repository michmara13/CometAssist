
from cometassist.datastore import get_db


def submit_ticket(client, title="Wi-Fi issue",
                  description="Cannot connect",
                  category_id=2):

    client.get("/tickets/new")

    with client.session_transaction() as session:
        token = session["csrf_token"]

    return client.post(
        "/tickets/new",
        data={
            "title": title,
            "description": description,
            "category_id": category_id,
            "csrf_token": token
        }
    )


def get_tickets(app):
    with app.app_context():
        return get_db().execute(
            "SELECT * FROM tickets"
        ).fetchall()


def test_successful_ticket_submission(app, client, sign_in):
    sign_in("stu001")

    submit_ticket(client)

    tickets = get_tickets(app)

    assert len(tickets) == 1
    assert tickets[0]["title"] == "Wi-Fi issue"
    assert tickets[0]["description"] == "Cannot connect"
    assert tickets[0]["student_id"] == 1


def test_default_status_and_priority(app, client, sign_in):
    sign_in("stu001")

    submit_ticket(client)

    tickets = get_tickets(app)

    assert len(tickets) == 1
    assert tickets[0]["status"] == "Open"
    assert tickets[0]["priority"] == "Normal"
    assert tickets[0]["escalated"] == 0


def test_network_category_routing(app, client, sign_in):
    sign_in("stu001")

    submit_ticket(client, category_id=2)

    tickets = get_tickets(app)

    assert len(tickets) == 1
    assert tickets[0]["team_id"] == 2


def test_account_category_routing(app, client, sign_in):
    sign_in("stu001")

    submit_ticket(client, category_id=1)

    tickets = get_tickets(app)

    assert len(tickets) == 1
    assert tickets[0]["team_id"] == 1


def test_empty_title_rejected(app, client, sign_in):
    sign_in("stu001")

    response = submit_ticket(client, title="")

    assert response.status_code == 400
    assert b"Title is required" in response.data
    assert len(get_tickets(app)) == 0


def test_empty_description_rejected(app, client, sign_in):
    sign_in("stu001")

    response = submit_ticket(client, description="")

    assert response.status_code == 400
    assert b"Description is required" in response.data
    assert len(get_tickets(app)) == 0


def test_invalid_category_rejected(app, client, sign_in):
    sign_in("stu001")

    response = submit_ticket(client, category_id=999)

    assert response.status_code == 400
    assert b"Choose an available category" in response.data
    assert len(get_tickets(app)) == 0

def test_unique_ticket_ids(app, client, sign_in):
    sign_in("stu001")

    submit_ticket(client)
    submit_ticket(client, title="Another issue")

    tickets = get_tickets(app)

    assert len(tickets) == 2
    assert tickets[0]["id"] != tickets[1]["id"]
