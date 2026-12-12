
from time import perf_counter
from cometassist.datastore import get_db


def test_home_page_performance(client, sign_in):
    sign_in("stu001")

    start = perf_counter()

    for i in range(25):
        response = client.get("/")
        assert response.status_code == 200

    elapsed = perf_counter() - start

    print(f"25 home requests: {elapsed:.4f} seconds")

    assert elapsed < 10


def test_ticket_submission_performance(app, client, sign_in):
    sign_in("stu001")

    client.get("/tickets/new")

    with client.session_transaction() as session:
        token = session["csrf_token"]

    start = perf_counter()

    for i in range(25):
        response = client.post(
            "/tickets/new",
            data={
                "title": f"Performance ticket {i + 1}",
                "description": "Performance testing",
                "category_id": 1,
                "csrf_token": token
            }
        )

        assert response.status_code == 302

    elapsed = perf_counter() - start

    print(f"25 submissions: {elapsed:.4f} seconds")

    with app.app_context():
        tickets = get_db().execute(
            "SELECT COUNT(*) FROM tickets"
        ).fetchone()[0]

    assert tickets == 25
    assert elapsed < 10


def test_mixed_workload_performance(app, client, sign_in):
    sign_in("stu001")

    client.get("/tickets/new")

    with client.session_transaction() as session:
        token = session["csrf_token"]

    times = []

    # 10 ticket submissions
    for i in range(10):
        start = perf_counter()

        response = client.post(
            "/tickets/new",
            data={
                "title": f"Workload ticket {i + 1}",
                "description": "Mixed performance testing",
                "category_id": 1,
                "csrf_token": token
            }
        )

        assert response.status_code == 302
        times.append(perf_counter() - start)

    # 8 student ticket list requests
    for i in range(8):
        start = perf_counter()

        response = client.get("/tickets/mine")

        assert response.status_code == 200
        assert b"Workload ticket 10" in response.data
        times.append(perf_counter() - start)

    sign_in("stf101")

    # 7 staff queue requests
    for i in range(7):
        start = perf_counter()

        response = client.get("/queue")

        assert response.status_code == 200
        assert b"Workload ticket 10" in response.data
        times.append(perf_counter() - start)

    with app.app_context():
        count = get_db().execute(
            "SELECT COUNT(*) FROM tickets"
        ).fetchone()[0]

    assert count == 10
    assert len(times) == 25

    print(f"25 mixed actions: {sum(times):.4f} seconds")
    print(f"Slowest action: {max(times):.4f} seconds")

    assert all(t < 10 for t in times)

