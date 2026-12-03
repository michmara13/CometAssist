-- Test data only. Every person here is fictional (no real personal data).
INSERT INTO support_teams (name, tier) VALUES
    ('Accounts and Access', 1),
    ('Network Services', 1),
    ('Tier 2 Support', 2);

INSERT INTO categories (name, tier1_team_id) VALUES
    ('Account and login', 1),
    ('Wi-Fi and network', 2),
    ('Software', 1),
    ('General inquiry', 1);

INSERT INTO users (campus_id, name, role, team_id) VALUES
    ('stu001', 'Alex Rivera', 'student', NULL),
    ('stu002', 'Jordan Lee', 'student', NULL),
    ('stf101', 'Sam Patel', 'staff', 1),
    ('stf102', 'Morgan Chen', 'staff', 2),
    ('stf201', 'Casey Brooks', 'staff', 3),
    ('adm001', 'Taylor Nguyen', 'admin', NULL);

INSERT INTO escalation_rule (id, time_limit_hours, tier2_team_id) VALUES (1, 24, 3);
