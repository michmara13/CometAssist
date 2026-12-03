"""Authentication component (P2 6.3): provides Identity.

CON-01 / ADR-02: this is a clearly labeled SIMULATION of campus single sign-on.
A tester picks a fictional user; no password is collected or stored. Replacing
it with real campus SSO should only require changes in this file.
"""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from .datastore import get_db

bp = Blueprint("auth", __name__)


@bp.route("/signin", methods=("GET", "POST"))
def signin():
    db = get_db()
    if request.method == "POST":
        user = db.execute(
            "SELECT id FROM users WHERE campus_id = ?", (request.form.get("campus_id", ""),)
        ).fetchone()
        if user is None:
            flash("Choose a test user to sign in.")
        else:
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("tickets.home"))

    users = db.execute(
        "SELECT u.campus_id, u.name, u.role, t.name AS team_name"
        " FROM users u LEFT JOIN support_teams t ON t.id = u.team_id"
        " ORDER BY CASE u.role WHEN 'student' THEN 0 WHEN 'staff' THEN 1 ELSE 2 END, u.name"
    ).fetchall()
    return render_template("signin.html", users=users)


@bp.route("/signout", methods=("POST",))
def signout():
    session.clear()
    return redirect(url_for("auth.signin"))
