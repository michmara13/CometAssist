"""Ticket Management: student submission and tracking, and team review (FR-01–05)."""
from datetime import datetime, timezone
import secrets
import sqlite3

from flask import (
    Blueprint, abort, current_app, flash, g, redirect, render_template,
    request, session, url_for,
)

from .access import login_required, role_required
from .configuration import get_categories
from .datastore import get_db, utc_now

bp = Blueprint("tickets", __name__)

TITLE_LIMIT = 200
DESCRIPTION_LIMIT = 10000
NEXT_STATUS = {"Open": "In Progress", "In Progress": "Resolved"}
TICKET_SELECT = """
    SELECT k.*, c.name AS category_name, t.name AS team_name,
           u.name AS student_name, u.campus_id AS student_campus_id
    FROM tickets k
    JOIN categories c ON c.id = k.category_id
    JOIN support_teams t ON t.id = k.team_id
    JOIN users u ON u.id = k.student_id
"""


def csrf_token():
    if "ticket_csrf_token" not in session:
        session["ticket_csrf_token"] = secrets.token_urlsafe(32)
    return session["ticket_csrf_token"]


def check_csrf():
    expected = session.get("ticket_csrf_token")
    supplied = request.form.get("csrf_token", "")
    if not expected or not secrets.compare_digest(expected.encode(), supplied.encode()):
        abort(400, description="This form has expired. Reload the page and try again.")


def get_visible_ticket(ticket_id):
    """Scope the database lookup to the reader; never reveal other users' tickets."""
    if g.user["role"] == "student":
        condition, value = "k.student_id = ?", g.user["id"]
    elif g.user["role"] == "staff":
        condition, value = "k.team_id = ?", g.user["team_id"]
    else:
        abort(403)
    ticket = get_db().execute(
        TICKET_SELECT + " WHERE k.id = ? AND " + condition, (ticket_id, value),
    ).fetchone()
    if ticket is None:
        abort(404)
    return ticket


@bp.app_template_filter("ticket_time")
def ticket_time(value):
    return datetime.fromisoformat(value).astimezone(timezone.utc).strftime(
        "%b %d, %Y at %H:%M UTC"
    )


@bp.app_template_filter("ticket_age")
def ticket_age(value):
    minutes = max(0, int((datetime.now(timezone.utc) - datetime.fromisoformat(value)).total_seconds() // 60))
    if minutes < 1:
        return "Less than a minute"
    if minutes < 60:
        return f"{minutes} min"
    if minutes < 1440:
        return f"{minutes // 60} hr"
    return f"{minutes // 1440} days"


@bp.route("/")
@login_required
def home():
    active_count = None
    if g.user["role"] == "staff":
        active_count = get_db().execute(
            "SELECT COUNT(*) FROM tickets WHERE team_id = ?"
            " AND status IN ('Open', 'In Progress')", (g.user["team_id"],),
        ).fetchone()[0]
    return render_template("home.html", active_count=active_count)


@bp.route("/tickets/new", methods=("GET", "POST"))
@role_required("student")
def submit_ticket():
    categories = get_categories()
    values = {field: "" for field in ("title", "description", "category_id")}
    errors = {}
    response_status = 200
    if request.method == "POST":
        check_csrf()
        values = {field: request.form.get(field, "").strip() for field in values}
        for field, label, limit in (
            ("title", "Title", TITLE_LIMIT),
            ("description", "Description", DESCRIPTION_LIMIT),
        ):
            if not values[field]:
                errors[field] = f"{label} is required."
            elif len(values[field]) > limit:
                errors[field] = f"{label} must be {limit:,} characters or fewer."
        if not any(str(c["id"]) == values["category_id"] for c in categories):
            errors["category_id"] = "Choose an available category."
        if errors:
            response_status = 400
        else:
            db = get_db()
            try:
                # Read routing in the INSERT so a changed category never sends
                # a request to an out-of-date or non-Tier-1 team.
                with db:
                    result = db.execute(
                        "INSERT INTO tickets"
                        " (title, description, category_id, student_id, team_id, submitted_at)"
                        " SELECT ?, ?, c.id, ?, c.tier1_team_id, ?"
                        " FROM categories c JOIN support_teams t ON t.id = c.tier1_team_id"
                        " WHERE c.id = ? AND t.tier = 1",
                        (values["title"], values["description"], g.user["id"],
                         utc_now(), values["category_id"]),
                    )
                if result.rowcount == 1:
                    flash(f"Request #{result.lastrowid} submitted successfully.")
                    return redirect(url_for("tickets.detail", ticket_id=result.lastrowid))
                errors["category_id"] = "This category is no longer available. Choose another."
                categories = get_categories()
                response_status = 400
            except sqlite3.Error:
                current_app.logger.exception("Could not save a support request")
                errors["save"] = "Your request could not be saved. Your entries are kept below. Please try again."
                response_status = 503
    return render_template(
        "ticket_form.html", categories=categories, values=values, errors=errors,
        csrf_token=csrf_token(), title_limit=TITLE_LIMIT, description_limit=DESCRIPTION_LIMIT,
    ), response_status


@bp.route("/tickets/mine")
@role_required("student")
def my_tickets():
    tickets = get_db().execute(
        TICKET_SELECT + " WHERE k.student_id = ? ORDER BY k.submitted_at DESC, k.id DESC",
        (g.user["id"],),
    ).fetchall()
    return render_template("ticket_list.html", tickets=tickets, is_queue=False)


@bp.route("/queue")
@role_required("staff")
def queue():
    tickets = get_db().execute(
        TICKET_SELECT + " WHERE k.team_id = ? AND k.status IN ('Open', 'In Progress')"
        " ORDER BY CASE k.priority WHEN 'High' THEN 0 ELSE 1 END, k.submitted_at, k.id",
        (g.user["team_id"],),
    ).fetchall()
    return render_template("ticket_list.html", tickets=tickets, is_queue=True)


@bp.route("/tickets/<int:ticket_id>")
@login_required
def detail(ticket_id):
    ticket = get_visible_ticket(ticket_id)
    return render_template(
        "ticket_detail.html", ticket=ticket,
        next_status=NEXT_STATUS.get(ticket["status"]), csrf_token=csrf_token(),
    )


@bp.route("/tickets/<int:ticket_id>/status", methods=("POST",))
@role_required("staff")
def update_status(ticket_id):
    ticket = get_visible_ticket(ticket_id)
    check_csrf()
    status = request.form.get("status", "")
    if status != NEXT_STATUS.get(ticket["status"]):
        abort(400, description="Requests must move from Open to In Progress, then Resolved.")
    db = get_db()
    try:
        with db:
            result = db.execute(
                "UPDATE tickets SET status = ? WHERE id = ? AND team_id = ? AND status = ?",
                (status, ticket_id, g.user["team_id"], ticket["status"]),
            )
        if result.rowcount != 1:
            abort(409, description="This request changed. Refresh the queue and try again.")
    except sqlite3.Error:
        current_app.logger.exception("Could not update request %s", ticket_id)
        flash("The status could not be saved. Please try again.")
        return redirect(url_for("tickets.detail", ticket_id=ticket_id))
    flash(f"Request #{ticket_id} is now {status}.")
    return redirect(url_for("tickets.detail", ticket_id=ticket_id))
