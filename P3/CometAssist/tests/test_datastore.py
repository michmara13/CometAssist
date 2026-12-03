"""Skeleton checks for the Data Store. Oracle sources: P2 3.1, QR-02, ADR-04."""
from cometassist import create_app
from cometassist.datastore import get_db


def test_initial_escalation_rule_is_24_hours(app):
    # P2 3.1: "The initial limit is 24 hours."
    with app.app_context():
        rule = get_db().execute("SELECT time_limit_hours FROM escalation_rule").fetchone()
    assert rule["time_limit_hours"] == 24


def test_saved_data_survives_a_restart(app):
    # QR-02 (skeleton version): a new app instance on the same file sees the data.
    with app.app_context():
        db = get_db()
        db.execute("UPDATE escalation_rule SET time_limit_hours = 6")
        db.commit()
    restarted = create_app({"TESTING": True, "DATABASE": app.config["DATABASE"]})
    with restarted.app_context():
        rule = get_db().execute("SELECT time_limit_hours FROM escalation_rule").fetchone()
    assert rule["time_limit_hours"] == 6
