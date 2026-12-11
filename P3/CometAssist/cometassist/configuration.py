"""Configuration component (P2 6.3): provides AdminService and ConfigQuery.

Owns UC-04 and FR-07, FR-08. Other components read settings only through
the ConfigQuery functions below (P2 6.6, low coupling).
"""
from flask import Blueprint, render_template

from .access import role_required
from .datastore import get_db

bp = Blueprint("configuration", __name__, url_prefix="/admin")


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


# ---- AdminService ------------------------------------------------------

# TODO FR-07: add or edit a category and its Tier 1 team.
@bp.route("/categories", methods=("GET", "POST"))
@role_required("admin")
def categories():
    return render_template("not_built.html", feature="Categories", req="FR-07")


# TODO FR-08 (UC-04): change the time limit (positive whole hours) and Tier 2 team.
@bp.route("/escalation", methods=("GET", "POST"))
@role_required("admin")
def escalation_settings():
    return render_template("not_built.html", feature="Escalation settings", req="FR-08")
