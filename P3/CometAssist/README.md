# CometAssist

Student support ticketing system for CS 3354, Fall 2026 (Team 08).
Python 3.12, Flask and SQLite, following the P2 design (ADR-01 to ADR-04).

## Run it

Requires Python 3.12 or later and Git.

```
git clone https://github.com/michmara13/CometAssist.git
cd CometAssist/P3/CometAssist
python (or py) -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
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

## Manage categories and escalation settings

The settings pages follow P2 FR-07, FR-08 and UC-04. Sign in as the
administrator (`adm001`):

- **Manage categories** lists every category and its Tier 1 team. Add a
  category, or choose **Edit** to rename one or change its team. A blank or
  duplicate name (ignoring case) or a missing or non-Tier-1 team is rejected
  without losing the other entries. New requests follow the saved team at
  once; requests already submitted keep their team. A category whose team is
  no longer Tier 1 is flagged so it can be repaired.
- **Change escalation settings** shows the current time limit and Tier 2 team.
  Save a whole number of hours from 1 to 8,760 (one year) and a Tier 2 team.
  Missing, zero, negative or fractional hours, or a missing or non-Tier-2
  team, are rejected and the previous rule stays in effect.

Only administrators can open or change these pages. Both forms use the same
CSRF tokens as the request forms. Settings are stored in the database and
survive sign-out and restarts.

## Automatic escalation

Escalation follows P2 FR-06, QAS-04 and ADR-03. While the app is running, a
background job checks once a minute for requests that are Open, Normal
priority, assigned to a Tier 1 team, not yet escalated, and at least the
saved time limit old. Each one moves to the saved Tier 2 team at High
priority, stays Open, and is marked escalated so it never escalates again.
In Progress, Resolved and Tier 2 requests are never moved.

Because the job reads the saved rule on every run, a changed time limit
applies within a minute to requests already waiting (UC-04). Escalated
requests appear first in the Tier 2 queue and are labeled **Escalated**; the
student's request page explains why the team and priority changed. If a staff
member changes a request's status at the moment it escalates, the change is
refused and they are asked to refresh.

To try it: sign in as `adm001`, set the time limit to 1 hour, then submit a
request as a student. To see it escalate without waiting, make the request
old enough in the database, or run

```
flask --app cometassist escalate
```

which escalates every overdue request immediately. The job does not run while
tests run; tests call `escalate_overdue(now)` with a fixed time instead.

## Run the tests

```
python -m pytest
```

`tests/test_tickets.py` covers submission and field validation, current category
routing, student/team isolation, queue ordering, allowed status transitions,
CSRF protection, escaped user text, database save failures, concurrent team
changes, and persistence of 25 requests across app instances. These automated
checks do not establish production load capacity. The form uses a single responsive column for the 360/1280-pixel
layout requirement (QR-03).

`tests/test_admin_settings.py` covers adding and editing categories, routing new
requests to an edited category, rejected names and teams, rejected time limits
(including zero, negative, fractional and non-numeric input), save failures,
admin-only access, CSRF protection, and settings surviving a restart.

`tests/test_escalation_scheduler.py` covers which requests escalate (including
the exact time-limit boundary and timestamps in other time zones), escalating
only once, changed limits and Tier 2 teams applying to waiting requests, queue
and student views after escalation, a status change racing an escalation, and
the background job running, recovering from a failed run, and checking at least
every five minutes (QAS-04).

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

