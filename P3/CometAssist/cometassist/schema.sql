-- CometAssist data store schema (P2 domain model, Figure 5.1; ADR-04).
DROP TABLE IF EXISTS tickets;
DROP TABLE IF EXISTS escalation_rule;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS support_teams;

CREATE TABLE support_teams (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name  TEXT NOT NULL UNIQUE,
    tier  INTEGER NOT NULL CHECK (tier IN (1, 2))
);

-- Students, staff members and administrators. Identity comes from the
-- (simulated) campus sign-in service; role and team are held here (P2 6.5).
CREATE TABLE users (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    campus_id  TEXT NOT NULL UNIQUE,
    name       TEXT NOT NULL,
    role       TEXT NOT NULL CHECK (role IN ('student', 'staff', 'admin')),
    team_id    INTEGER REFERENCES support_teams (id),
    CHECK ((role = 'staff') = (team_id IS NOT NULL))
);

CREATE TABLE categories (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    name           TEXT NOT NULL UNIQUE,
    tier1_team_id  INTEGER NOT NULL REFERENCES support_teams (id)
);

CREATE TABLE tickets (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    title         TEXT NOT NULL,
    description   TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'Open'
                  CHECK (status IN ('Open', 'In Progress', 'Resolved')),
    priority      TEXT NOT NULL DEFAULT 'Normal'
                  CHECK (priority IN ('Normal', 'High')),
    category_id   INTEGER NOT NULL REFERENCES categories (id),
    student_id    INTEGER NOT NULL REFERENCES users (id),
    team_id       INTEGER NOT NULL REFERENCES support_teams (id),
    submitted_at  TEXT NOT NULL,          -- UTC, ISO 8601
    escalated     INTEGER NOT NULL DEFAULT 0 CHECK (escalated IN (0, 1))
);

-- Serve the student list (FR-03) and the team queue (FR-04) without
-- scanning every ticket as the table grows.
CREATE INDEX tickets_by_student ON tickets (student_id, submitted_at);
CREATE INDEX tickets_by_team_status ON tickets (team_id, status);

-- Exactly one escalation rule (FR-08). Initial limit is 24 hours.
CREATE TABLE escalation_rule (
    id                INTEGER PRIMARY KEY CHECK (id = 1),
    time_limit_hours  INTEGER NOT NULL CHECK (time_limit_hours > 0),
    tier2_team_id     INTEGER NOT NULL REFERENCES support_teams (id)
);
