"""
pims_action_engine.py
------------------------
Converts a defect's engineering status + risk level into a concrete action:
what to do, and by when -- the same logic we used by hand for the
Meadowbrook plan, now automated.

Reference year = 2026 (the most recent ILI run), used to calculate real
due-dates from the response windows in ASME B31.8S Table 5.6.1-1
(>50% SMYS band, matching Pipeline MB-01's actual operating stress).
"""

CURRENT_YEAR = 2026


def determine_action(engineering_status: str, pf_maop_ratio: float, risk_level: str):
    """
    Returns (action_type, due_date_str, due_year) for a single defect.
    """
    if engineering_status == "Immediate":
        return "Excavate & Repair Now", "Within 5 days", CURRENT_YEAR

    if engineering_status == "Scheduled":
        if pf_maop_ratio <= 1.25:
            due_year = CURRENT_YEAR + 5
        else:  # up to 1.39
            due_year = CURRENT_YEAR + 10
        return "Schedule Repair", f"By {due_year}", due_year

    # Monitored -- reassess at the next ILI cycle. This pipeline runs at
    # >50% SMYS, so the maximum allowed interval is 5 years (Table 5.6.1-1).
    due_year = CURRENT_YEAR + 5
    return "Continue Monitoring / Next ILI", f"By {due_year}", due_year


def build_action_plan(defect_results):
    """
    defect_results: list of dicts with 'defect', 'pf_maop_ratio',
    'engineering_status', 'risk_index', 'risk_level'.

    Returns the same list enriched with action_type, due_date, due_year,
    and priority (1 = most urgent), sorted by priority.
    """
    urgency_order = {"Immediate": 0, "Scheduled": 1, "Monitored": 2}

    plan = []
    for r in defect_results:
        action_type, due_date, due_year = determine_action(
            r["engineering_status"], r["pf_maop_ratio"], r["risk_level"]
        )
        plan.append({**r, "action_type": action_type, "due_date": due_date, "due_year": due_year})

    plan.sort(key=lambda r: (
        urgency_order[r["engineering_status"]],
        -r["risk_index"],
    ))

    for i, r in enumerate(plan, start=1):
        r["priority"] = i

    return plan
