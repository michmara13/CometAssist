"""Ticket Management component (P2 6.3): provides TicketService.

Owns UC-01 (submit), UC-03 (handle) and FR-01 to FR-05.
Only the home page is built in the skeleton; the TODO routes are for the
feature owners to implement on their own branches.
"""
from flask import Blueprint, g, render_template

from .access import login_required, role_required

bp = Blueprint("tickets", __name__)


@bp.route("/")
@login_required
def home():
    return render_template("home.html")


# TODO FR-01, FR-02 (UC-01): ticket form and submission with category routing.
@bp.route("/tickets/new", methods=("GET", "POST"))
@role_required("student")
def submit_ticket():
    return render_template("not_built.html", feature="Submit a ticket", req="FR-01, FR-02")


# TODO FR-03: a student's own tickets, with status, priority and team.
@bp.route("/tickets/mine")
@role_required("student")
def my_tickets():
    return render_template("not_built.html", feature="My tickets", req="FR-03")


# TODO FR-04, FR-05 (UC-03): team queue ordered High first then oldest,
# ticket detail, and Open -> In Progress -> Resolved status changes.
@bp.route("/queue")
@role_required("staff")
def queue():
    return render_template("not_built.html", feature="Team queue", req="FR-04, FR-05")
