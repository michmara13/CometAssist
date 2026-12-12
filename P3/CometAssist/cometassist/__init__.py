"""CometAssist application factory.

Each module below is one component from the P2 component view (Figure 6.3).
"""
import os

from flask import Flask


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        # Development-only default. Set COMETASSIST_SECRET_KEY outside the
        # repository for any shared deployment; never commit a real key.
        SECRET_KEY=os.environ.get("COMETASSIST_SECRET_KEY", "dev-only-not-secret"),
        DATABASE=os.path.join(app.instance_path, "cometassist.sqlite"),
        # Browsers won't send the session cookie on cross-site form posts,
        # which backs up the CSRF tokens on ticket forms and covers sign-out.
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config is not None:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)

    from . import datastore, access, auth, tickets, configuration, escalation

    datastore.init_app(app)        # Data Store
    access.init_app(app)           # Access Control
    app.register_blueprint(auth.bp)            # Authentication
    app.register_blueprint(tickets.bp)         # Ticket Management
    app.register_blueprint(configuration.bp)   # Configuration
    escalation.init_app(app)       # Escalation Scheduler

    @app.after_request
    def set_security_headers(response):
        # Stop other sites framing the status buttons (clickjacking) and
        # browsers guessing content types.
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        return response

    return app
