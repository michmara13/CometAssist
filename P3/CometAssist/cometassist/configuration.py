"""Configuration component (P2 6.3): provides AdminService and ConfigQuery.

Owns UC-04 and FR-07, FR-08. Other components read settings only through
the ConfigQuery functions below (P2 6.6, low coupling).
"""
import re
import sqlite3

from flask import (
    Blueprint, current_app, flash, redirect, render_template, request, url_for,
)

from .access import check_csrf, csrf_token, role_required
from .datastore import get_db

bp = Blueprint("configuration", __name__, url_prefix="/admin")

CATEGORY_NAME_LIMIT = 100
MAX_TIME_LIMIT_HOURS = 8760  # One year; keeps escalation date arithmetic sane.
WHOLE_NUMBER = re.compile(r"[0-9]+")


# ---- ConfigQuery -------------------------------------------------------

def get_categories():
    return get_db().execute(
        "SELECT c.id, c.name, c.tier1_team_id, t.name AS team_name"
        " FROM categories c JOIN support_teams t ON t.id = c.tier1_team_id"
        " WHERE t.tier = 1"
        " ORDER BY c.name"
    ).fetchall()


def get_escalation_rule():
    return get_db().execute(
        "SELECT r.time_limit_hours, r.tier2_team_id, t.name AS team_name"
        " FROM escalation_rule r JOIN support_teams t ON t.id = r.tier2_team_id"
        " WHERE r.id = 1"
    ).fetchone()


def get_teams(tier):
    return get_db().execute(
        "SELECT id, name FROM support_teams WHERE tier = ? ORDER BY name", (tier,),
    ).fetchall()


# ---- AdminService ------------------------------------------------------

def find_team(teams, team_id):
    """Return the team from teams whose id matches the submitted text, or None."""
    return next((t for t in teams if str(t["id"]) == team_id), None)


@bp.route("/categories", methods=("GET", "POST"))
@role_required("admin")
def categories():
    """FR-07: add a category, or edit one's name and Tier 1 team."""
    db = get_db()
    # Admins see every category, including any whose team is no longer Tier 1,
    # so they can repair it.
    all_categories = db.execute(
        "SELECT c.id, c.name, c.tier1_team_id, t.name AS team_name, t.tier"
        " FROM categories c JOIN support_teams t ON t.id = c.tier1_team_id"
        " ORDER BY c.name"
    ).fetchall()
    teams = get_teams(1)
    errors = {}
    response_status = 200

    if request.method == "POST":
        check_csrf()
        values = {f: request.form.get(f, "").strip()
                  for f in ("category_id", "name", "tier1_team_id")}
        editing = None
        if values["category_id"]:
            editing = next((c for c in all_categories
                            if str(c["id"]) == values["category_id"]), None)
            if editing is None:
                errors["save"] = "That category no longer exists. Choose it again from the list."

        if not values["name"]:
            errors["name"] = "Category name is required."
        elif len(values["name"]) > CATEGORY_NAME_LIMIT:
            errors["name"] = f"Category name must be {CATEGORY_NAME_LIMIT} characters or fewer."
        elif db.execute(
            "SELECT 1 FROM categories WHERE name = ? COLLATE NOCASE AND id IS NOT ?",
            (values["name"], editing["id"] if editing else None),
        ).fetchone():
            errors["name"] = "Another category already has this name."

        team = find_team(teams, values["tier1_team_id"])
        if team is None:
            errors["tier1_team_id"] = "Choose a Tier 1 support team."

        if not errors:
            try:
                with db:
                    if editing:
                        db.execute(
                            "UPDATE categories SET name = ?, tier1_team_id = ? WHERE id = ?",
                            (values["name"], team["id"], editing["id"]),
                        )
                    else:
                        db.execute(
                            "INSERT INTO categories (name, tier1_team_id) VALUES (?, ?)",
                            (values["name"], team["id"]),
                        )
            except sqlite3.Error as error:
                if isinstance(error, sqlite3.IntegrityError) and "UNIQUE" in str(error):
                    # Another admin saved the same name since the check above.
                    errors["name"] = "Another category already has this name."
                else:
                    current_app.logger.exception("Could not save a category")
                    errors["save"] = ("The category could not be saved. Your entries are kept"
                                      " below. Please try again.")
                    response_status = 503
            else:
                verb = "updated" if editing else "added"
                flash(f"Category “{values['name']}” {verb}. New requests in this"
                      f" category go to {team['name']}.")
                return redirect(url_for("configuration.categories"))
        if response_status == 200:
            response_status = 400
    else:
        values = {"category_id": "", "name": "", "tier1_team_id": ""}
        edit_id = request.args.get("edit", "")
        editing = next((c for c in all_categories if str(c["id"]) == edit_id), None)
        if editing:
            values = {"category_id": str(editing["id"]), "name": editing["name"],
                      "tier1_team_id": str(editing["tier1_team_id"])}

    return render_template(
        "admin_categories.html", categories=all_categories, teams=teams,
        values=values, editing=editing, errors=errors, csrf_token=csrf_token(),
        name_limit=CATEGORY_NAME_LIMIT,
    ), response_status


@bp.route("/escalation", methods=("GET", "POST"))
@role_required("admin")
def escalation_settings():
    """FR-08 / UC-04: change the time limit (positive whole hours) and Tier 2 team."""
    rule = get_escalation_rule()
    teams = get_teams(2)
    errors = {}
    response_status = 200
    values = {"time_limit_hours": str(rule["time_limit_hours"]) if rule else "",
              "tier2_team_id": str(rule["tier2_team_id"]) if rule else ""}

    if request.method == "POST":
        check_csrf()
        values = {f: request.form.get(f, "").strip()
                  for f in ("time_limit_hours", "tier2_team_id")}
        hours = values["time_limit_hours"]
        if not hours:
            errors["time_limit_hours"] = "Enter a time limit in hours."
        elif not WHOLE_NUMBER.fullmatch(hours) or int(hours) < 1:
            errors["time_limit_hours"] = "The time limit must be a whole number of hours, 1 or more."
        elif int(hours) > MAX_TIME_LIMIT_HOURS:
            errors["time_limit_hours"] = f"The time limit must be {MAX_TIME_LIMIT_HOURS:,} hours or fewer."

        team = find_team(teams, values["tier2_team_id"])
        if team is None:
            errors["tier2_team_id"] = "Choose a Tier 2 support team."

        if not errors:
            db = get_db()
            try:
                with db:
                    updated = db.execute(
                        "UPDATE escalation_rule SET time_limit_hours = ?, tier2_team_id = ?"
                        " WHERE id = 1", (int(hours), team["id"]),
                    ).rowcount
                    if not updated:  # init-db creates the row; recover if it's missing.
                        db.execute(
                            "INSERT INTO escalation_rule (id, time_limit_hours, tier2_team_id)"
                            " VALUES (1, ?, ?)", (int(hours), team["id"]),
                        )
            except sqlite3.Error:
                current_app.logger.exception("Could not save the escalation rule")
                errors["save"] = ("The settings could not be saved. The previous rule is"
                                  " still in effect. Please try again.")
                response_status = 503
            else:
                unit = "hour" if int(hours) == 1 else "hours"
                flash(f"Saved. Open Tier 1 requests now escalate to {team['name']} after"
                      f" {int(hours)} {unit}. This applies to all open Tier 1 requests.")
                return redirect(url_for("configuration.escalation_settings"))
        if response_status == 200:
            response_status = 400

    return render_template(
        "admin_escalation.html", rule=rule, teams=teams, values=values,
        errors=errors, csrf_token=csrf_token(), max_hours=MAX_TIME_LIMIT_HOURS,
    ), response_status
