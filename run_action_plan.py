"""
run_action_plan.py
---------------------
The FINAL step of the whole chain:

  Finding -> Matching -> Integrity Defect -> Growth -> Engineering
  Assessment -> Risk -> [THIS STEP] Action / Priority -> Integrity Plan

Takes the final risk ranking and turns it into a real, dated action plan --
exactly the Meadowbrook-style table we built by hand at the start, now
generated automatically from 36 real (synthetic) defects.
"""

import csv
from run_full_risk_pipeline import final_results
from pims_action_engine import build_action_plan


def section(title):
    print()
    print("=" * 100)
    print(title)
    print("=" * 100)


plan = build_action_plan(final_results)

section("PIPELINE MB-01 -- INTEGRITY ACTION PLAN (auto-generated)")
print(f"  {'Pri':<5}{'Defect':<8}{'Pf/MAOP':<10}{'Risk':<8}{'Status':<12}{'Action':<34}Due")
print("  " + "-" * 100)
for r in plan:
    print(f"  {r['priority']:<5}{r['defect']:<8}{r['pf_maop_ratio']:<10}{r['risk_level']:<8}"
          f"{r['engineering_status']:<12}{r['action_type']:<34}{r['due_date']}")

section("2027-2036 WORK PROGRAM (grouped by due year)")
by_year = {}
for r in plan:
    by_year.setdefault(r["due_year"], []).append(r["defect"])

for year in sorted(by_year):
    defects = by_year[year]
    print(f"  {year}: {len(defects)} defect(s) -> {', '.join(defects)}")

section("SUMMARY")
print(f"  Total defects in plan: {len(plan)}")
immediate_count = sum(1 for r in plan if r["engineering_status"] == "Immediate")
scheduled_count = sum(1 for r in plan if r["engineering_status"] == "Scheduled")
monitored_count = sum(1 for r in plan if r["engineering_status"] == "Monitored")
print(f"  Requiring action within days:    {immediate_count}")
print(f"  Requiring scheduled repair:      {scheduled_count}")
print(f"  Monitoring only (next ILI):      {monitored_count}")

with open("integrity_action_plan.csv", "w", newline="") as f:
    fieldnames = ["priority", "defect", "pf_maop_ratio", "engineering_status",
                  "risk_index", "risk_level", "action_type", "due_date", "due_year"]
    w = csv.DictWriter(f, fieldnames=fieldnames)
    w.writeheader()
    for r in plan:
        w.writerow({k: r[k] for k in fieldnames})

print("\n  Saved: integrity_action_plan.csv")
print("  This is the final deliverable -- the same output a client would receive.")
