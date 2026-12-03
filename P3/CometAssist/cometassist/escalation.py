"""Escalation Scheduler component (P2 6.3). Answers FR-06, QAS-04, ADR-03.

ADR-03: a periodic job inside the application, not a message broker.
"""


def escalate_overdue(now):
    """Escalate every overdue ticket once and return how many were escalated.

    TODO FR-06: a ticket is overdue when it is Open, Normal priority, not yet
    escalated, assigned to a Tier 1 team, and (now - submitted_at) has reached
    the rule's time limit. Escalating sets priority High, team = the rule's
    Tier 2 team, escalated = 1, and keeps status Open.
    Read the rule through configuration.get_escalation_rule().
    Taking `now` as a parameter lets tests control time.
    """
    raise NotImplementedError("FR-06 not built yet")


def init_app(app):
    # TODO ADR-03: start a background job that calls escalate_overdue every
    # minute. Do not start it when app.config["TESTING"] is true.
    pass
