
from cometassist.datastore import get_db


def get_rule(app):
    with app.app_context():
        return get_db().execute(
            "SELECT * FROM escalation_rule WHERE id = 1"
        ).fetchone()


def get_category(app, category_id):
    with app.app_context():
        return get_db().execute(
            "SELECT * FROM categories WHERE id = ?",
            (category_id,)
        ).fetchone()


def update_rule(client, hours, team_id=3):
    return client.post(
        "/admin/escalation",
        data={
            "time_limit_hours": hours,
            "tier2_team_id": team_id
        }
    )


def test_category_routing_updated(app, client, sign_in):
    sign_in("adm001")

    client.post(
        "/admin/categories",
        data={
            "category_id": 1,
            "name": "Account and login",
            "tier1_team_id": 2
        }
    )

    assert get_category(app, 1)["tier1_team_id"] == 2


def test_valid_escalation_limit(app, client, sign_in):
    sign_in("adm001")

    update_rule(client, 12)

    assert get_rule(app)["time_limit_hours"] == 12


def test_negative_limit_rejected(app, client, sign_in):
    sign_in("adm001")

    update_rule(client, -5)

    assert get_rule(app)["time_limit_hours"] == 24


def test_zero_limit_rejected(app, client, sign_in):
    sign_in("adm001")

    update_rule(client, 0)

    assert get_rule(app)["time_limit_hours"] == 24


def test_fractional_limit_rejected(app, client, sign_in):
    sign_in("adm001")

    update_rule(client, 1.5)

    assert get_rule(app)["time_limit_hours"] == 24


def test_tier_one_escalation_rejected(app, client, sign_in):
    sign_in("adm001")

    update_rule(client, 12, team_id=1)

    rule = get_rule(app)

    assert rule["tier2_team_id"] == 3
    assert rule["time_limit_hours"] == 24


def test_valid_tier_two_team_accepted(app, client, sign_in):
    with app.app_context():
        db = get_db()

        result = db.execute(
            "INSERT INTO support_teams (name, tier) VALUES (?, ?)",
            ("Additional Tier 2 Team", 2)
        )

        team_id = result.lastrowid
        db.commit()

    sign_in("adm001")

    update_rule(client, 12, team_id)

    rule = get_rule(app)

    assert rule["tier2_team_id"] == team_id
    assert rule["time_limit_hours"] == 12
