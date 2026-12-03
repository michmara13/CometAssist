"""Data Store component (P2 6.3): provides DataAccess. ADR-04: one SQLite file.

Other components get a connection with get_db() and never open the file
themselves, so the storage choice stays hidden behind this module.
"""
import sqlite3
from datetime import datetime, timezone

import click
from flask import current_app, g


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(with_seed=True):
    """Create every table from scratch. Deletes existing data."""
    db = get_db()
    with current_app.open_resource("schema.sql") as f:
        db.executescript(f.read().decode("utf8"))
    if with_seed:
        with current_app.open_resource("seed.sql") as f:
            db.executescript(f.read().decode("utf8"))
    db.commit()


def utc_now():
    """Current time in UTC as an ISO 8601 string, the format stored in tickets."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@click.command("init-db")
@click.option("--no-seed", is_flag=True, help="Create empty tables without test data.")
def init_db_command(no_seed):
    """Reset the database and load the fictional test data."""
    init_db(with_seed=not no_seed)
    click.echo("Database initialized.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
