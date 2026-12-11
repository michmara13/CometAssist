# CometAssist

Student support ticketing system for CS 3354, Fall 2026 (Team 08).
Python 3.12, Flask and SQLite, following the P2 design (ADR-01 to ADR-04).

## Run it

Requires Python 3.12 or later and Git.

```
git clone https://github.com/michmara13/CometAssist.git
cd CometAssist/P3/CometAssist
python (or py) -m venv .venv
# Windows: .venv\\Scripts\\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
flask --app cometassist init-db
flask --app cometassist run
```

Open http://127.0.0.1:5000 and pick a test user. Sign-in is a labeled
simulation of campus SSO (CON-01, ADR-02). All test users are fictional.

`flask --app cometassist init-db` resets the database and reloads test data.

If macOS is using port 5000, run `flask --app cometassist run --port 5001`
and open http://127.0.0.1:5001 instead.

## Submit and review requests

The request form follows P2 section 3.1 (FR-01 to FR-05) and UC-01/UC-03:

- Sign in as a student (`stu001` or `stu002`), then choose **Submit a request**.
  Enter a title, description, and category. Blank or whitespace-only fields
  and unavailable categories are rejected without losing the other entries.
- Categories come from the saved project configuration: Account and login,
  Wi-Fi and network, Software, and General inquiry. Each category routes to its
  configured Tier 1 team. The signed-in student's name and campus ID identify
  the submitter; the established form does not require phone or email details.
- A saved request receives a unique ID, Open status, Normal priority, and a
  UTC submission time. The confirmation page shows the request and assigned team.
- **My requests** shows only the signed-in student's requests, newest first,
  including resolved requests. Select a request to see its full description,
  category, status, priority, and team.
- Staff use **Open the team queue**. `stf101` belongs to Accounts and Access,
  `stf102` to Network Services, and `stf201` to Tier 2 Support. Staff see only
  their team's Open and In Progress requests, High priority first and then
  oldest first. Open a request and mark it **In Progress**, then **Resolved**.
  Resolved requests leave the active queue and remain available to their student.

Requests are stored in `instance/cometassist.sqlite` and survive sign-out and
application restarts. Restarting with `flask --app cometassist run` preserves
them; **do not run `init-db` to restart**, because it deletes saved data.
No database migration or reset is needed for this workflow on an existing setup.

The form limits titles to 200 characters and descriptions to 10,000 characters
on both client and server. Submission and status-update forms use session-bound
CSRF tokens. Students cannot change statuses, and neither other students,
unassigned staff, nor administrators can read a request through its URL.
Status changes follow Open → In Progress → Resolved; resolved requests cannot
be reopened. Concurrent team or status changes require refreshing before retrying.

Automatic escalation (FR-06) and administrator editing of categories and
escalation settings (FR-07/FR-08) are still unimplemented.

## Run the tests

```
python -m pytest
```

`tests/test_tickets.py` covers submission and field validation, current category
routing, student/team isolation, queue ordering, allowed status transitions,
CSRF protection, escaped user text, database save failures, concurrent team
changes, and persistence of 25 requests across app instances. These automated
checks do not establish the escalation timing requirements or production load
capacity. The form uses a single responsive column for the 360/1280-pixel
layout requirement (QR-03).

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

