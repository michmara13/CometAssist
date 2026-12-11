"""Access Control component (P2 6.3): provides AccessCheck. Answers QAS-03 / QR-04.

Every request loads the signed-in user into g.user. Routes declare who may
use them with @login_required or @role_required(...).
"""
import functools
import secrets

from flask import abort, g, redirect, request, session, url_for

from .datastore import get_db


def csrf_token():
    """The session's form token; every form that changes data includes it."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def check_csrf():
    expected = session.get("csrf_token")
    supplied = request.form.get("csrf_token", "")
    if not expected or not secrets.compare_digest(expected.encode(), supplied.encode()):
        abort(400, description="This form has expired. Reload the page and try again.")


def load_signed_in_user():
    user_id = session.get("user_id")
    g.user = None
    # Stylesheets and other static files don't need the user, so skip the query.
    if user_id is not None and request.endpoint != "static":
        g.user = get_db().execute(
            "SELECT u.id, u.campus_id, u.name, u.role, u.team_id, t.name AS team_name"
            " FROM users u LEFT JOIN support_teams t ON t.id = u.team_id"
            " WHERE u.id = ?",
            (user_id,),
        ).fetchone()


def login_required(view):
    @functools.wraps(view)
    def wrapped(**kwargs):
        if g.user is None:
            return redirect(url_for("auth.signin"))
        return view(**kwargs)
    return wrapped


def role_required(*roles):
    """Allow only signed-in users whose role is in roles; others get 403."""
    def decorator(view):
        @functools.wraps(view)
        def wrapped(**kwargs):
            if g.user["role"] not in roles:
                abort(403)
            return view(**kwargs)
        return login_required(wrapped)
    return decorator


def init_app(app):
    app.before_request(load_signed_in_user)
