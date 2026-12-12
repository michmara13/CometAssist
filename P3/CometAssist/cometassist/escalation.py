"""Escalation Scheduler component (P2 6.3). Answers FR-06, QAS-04, ADR-03.

ADR-03: a periodic job inside the application, not a message broker.
"""
from datetime import datetime, timedelta, timezone
import threading

import click
from flask.cli import with_appcontext

from .configuration import get_escalation_rule
from .datastore import get_db

# QAS-04 / UC-04 allow up to five minutes; checking every minute leaves margin.
DEFAULT_INTERVAL_SECONDS = 60


def escalate_overdue(now):
    """Escalate every overdue ticket once and return how many were escalated.

    A ticket is overdue when it is Open, Normal priority, not yet escalated,
    assigned to a Tier 1 team, and (now - submitted_at) has reached the rule's
    time limit. Escalating sets priority High, team = the rule's Tier 2 team,
    escalated = 1, and keeps status Open (P2 3.1, FR-06).

    Reading the rule on every run means a changed limit applies to tickets
    already waiting (UC-04). Taking `now` as a parameter lets tests control time.
    """
    rule = get_escalation_rule()
    if rule is None:
        return 0
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    cutoff = (now - timedelta(hours=rule["time_limit_hours"])).astimezone(timezone.utc)

    db = get_db()
    # One UPDATE checks and changes each ticket atomically, so a ticket can't
    # escalate twice or be escalated while staff move it to In Progress.
    # julianday() compares the stored timestamps as times, not text.
    with db:
        result = db.execute(
            "UPDATE tickets SET priority = 'High', team_id = :tier2, escalated = 1"
            " WHERE status = 'Open' AND priority = 'Normal' AND escalated = 0"
            "   AND team_id IN (SELECT id FROM support_teams WHERE tier = 1)"
            "   AND julianday(submitted_at) <= julianday(:cutoff)"
            "   AND EXISTS (SELECT 1 FROM support_teams WHERE id = :tier2 AND tier = 2)",
            {"tier2": rule["tier2_team_id"], "cutoff": cutoff.isoformat()},
        )
    return result.rowcount


def run_scheduler(app, stop, interval):
    """Call escalate_overdue every `interval` seconds until `stop` is set."""
    while not stop.wait(interval):
        with app.app_context():
            try:
                count = escalate_overdue(datetime.now(timezone.utc))
                if count:
                    app.logger.info("Escalated %s overdue request(s)", count)
            except Exception:
                # Keep the job alive; the next run retries (QAS-04).
                app.logger.exception("Escalation run failed; retrying next interval")


def start_scheduler(app):
    """Start the background job once per app. Returns its stop event."""
    if "escalation_stop" in app.extensions:
        return app.extensions["escalation_stop"]
    stop = threading.Event()
    interval = app.config.get("ESCALATION_INTERVAL_SECONDS", DEFAULT_INTERVAL_SECONDS)
    thread = threading.Thread(
        target=run_scheduler, args=(app, stop, interval),
        name="escalation-scheduler", daemon=True,
    )
    thread.start()
    app.extensions["escalation_stop"] = stop
    return stop


@click.command("escalate")
@with_appcontext
def escalate_command():
    """Escalate overdue requests now, without waiting for the background job."""
    count = escalate_overdue(datetime.now(timezone.utc))
    click.echo(f"Escalated {count} overdue request(s).")


def init_app(app):
    app.cli.add_command(escalate_command)
    # Tests call escalate_overdue directly with a fixed time instead.
    if not app.config.get("TESTING") and app.config.get("ESCALATION_SCHEDULER", True):
        start_scheduler(app)
