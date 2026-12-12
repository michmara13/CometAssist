
from cometassist import create_app
from cometassist.datastore import get_db


def test_tickets_and_settings_survive_restart(app):

    with app.app_context():
        db = get_db()

        for i in range(25):
            db.execute(
                """
                INSERT INTO tickets (
                    title, description, category_id,
                    student_id, team_id, submitted_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    f"Ticket {i + 1}",
                    "Persistence test",
                    1, 1, 1,
                    "2026-12-10T12:00:00+00:00"
                )
            )

        db.execute(
            "UPDATE escalation_rule SET time_limit_hours = 12"
        )

        db.execute(
            "UPDATE categories SET tier1_team_id = 2 WHERE id = 1"
        )

        db.commit()

        original_tickets = db.execute(
            "SELECT * FROM tickets ORDER BY id"
        ).fetchall()

    restarted = create_app({
        "TESTING": True,
        "DATABASE": app.config["DATABASE"]
    })

    with restarted.app_context():
        db = get_db()

        saved_tickets = db.execute(
            "SELECT * FROM tickets ORDER BY id"
        ).fetchall()

        rule = db.execute(
            "SELECT * FROM escalation_rule"
        ).fetchone()

        category = db.execute(
            "SELECT * FROM categories WHERE id = 1"
        ).fetchone()

        assert len(saved_tickets) == 25
        assert saved_tickets == original_tickets
        assert rule["time_limit_hours"] == 12
        assert category["tier1_team_id"] == 2
