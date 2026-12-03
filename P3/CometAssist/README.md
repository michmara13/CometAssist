# CometAssist

Student support ticketing system for CS 3354, Fall 2026 (Team 08).
Python 3.12, Flask and SQLite, following the P2 design (ADR-01 to ADR-04).

## Run it

Requires Python 3.12 or later and Git.

```
git clone https://github.com/michmara13/CometAssist.git
cd CometAssist
python (or py) -m venv .venv
# Windows: .venv\\Scripts\\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
flask --app cometassist init-db
flask --app cometassist run
```

Open http://127.0.0.1:5000 and pick a test user. Sign-in is a labeled
simulation of campus SSO (CON-01, ADR-02). All test users are fictional.

`flask --app cometassist init-db` resets the database and reloads test data.

## Run the tests

```
python -m pytest
```

## Where things are

Each module in `cometassist/` is one component from the P2 component view:

|Component|File|Owns|
|-|-|-|
|Authentication|`auth.py`|Simulated sign-in (CON-01)|
|Access Control|`access.py`|Role and team rules (QR-04)|
|Ticket Management|`tickets.py`|FR-01 to FR-05, UC-01, UC-03|
|Configuration|`configuration.py`|FR-07, FR-08, UC-04|
|Escalation Scheduler|`escalation.py`|FR-06, QAS-04|
|Data Store|`datastore.py`, `schema.sql`, `seed.sql`|QR-02|
|Web Client|`templates/`, `static/`|Pages|

Pages marked "isn't built yet" and functions marked `TODO` are open work.

