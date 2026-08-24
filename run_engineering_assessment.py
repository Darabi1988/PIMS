"""
run_engineering_assessment.py
-------------------------------
Takes the Integrity Defect chains from run_matching.py (depth + length
history per defect), computes Predicted Failure Pressure for the LATEST
available reading of each defect, and classifies the response.

This is the direct continuation of: Finding -> Matching -> Integrity Defect
-> Growth -> [THIS STEP: Engineering Assessment] -> Risk -> Action
"""

import csv
from run_matching import chains, findings_by_id
from pims_engineering_assessment import (
    predicted_failure_pressure, classify_response,
    MAOP_MPA, PCT_SMYS, OD_MM, WT_MM, SMYS_MPA
)


def section(title):
    print()
    print("=" * 78)
    print(title)
    print("=" * 78)


section("PIPELINE MB-01 -- OPERATING CONDITIONS")
print(f"  OD: {OD_MM} mm   |   WT: {WT_MM} mm   |   SMYS: {SMYS_MPA} MPa (X65)")
print(f"  MAOP: {MAOP_MPA} MPa (70 bar)   |   Operating stress: {PCT_SMYS}% SMYS")
print(f"  -> Using the >50% SMYS response-window band (Table 5.6.1-1)")

# ---------------------------------------------------------------------------
# For each defect chain, take the LATEST available reading and assess it
# ---------------------------------------------------------------------------
results = []
for i, chain in enumerate(chains, start=1):
    # pick the most recent year that has data
    latest_year = None
    for year in ("2026", "2023", "2020"):
        if year in chain:
            latest_year = year
            break
    if latest_year is None:
        continue

    f = findings_by_id[chain[latest_year]]
    depth = f["depth_mm"]
    length = f["length_mm"]

    pf = predicted_failure_pressure(depth, length)
    ratio, status, action = classify_response(pf)

    results.append({
        "defect": f"D{i:03d}",
        "latest_year": latest_year,
        "depth_mm": depth,
        "length_mm": length,
        "pf_mpa": pf,
        "pf_maop_ratio": round(ratio, 2),
        "status": status,
        "action": action,
    })

# Sort by urgency: Immediate first, then Scheduled, then Monitored
priority_order = {"Immediate": 0, "Scheduled": 1, "Monitored": 2}
results.sort(key=lambda r: (priority_order[r["status"]], r["pf_maop_ratio"]))

# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
section("ENGINEERING ASSESSMENT -- ALL DEFECTS, RANKED BY URGENCY")
print(f"  {'Defect':<8}{'Latest':<8}{'Depth':<8}{'Length':<8}{'Pf(MPa)':<10}{'Pf/MAOP':<10}{'Status':<12}Action")
print("  " + "-" * 95)
for r in results:
    print(f"  {r['defect']:<8}{r['latest_year']:<8}{r['depth_mm']:<8}{r['length_mm']:<8}"
          f"{r['pf_mpa']:<10}{r['pf_maop_ratio']:<10}{r['status']:<12}{r['action']}")

# ---------------------------------------------------------------------------
# Summary counts
# ---------------------------------------------------------------------------
section("SUMMARY")
counts = {"Immediate": 0, "Scheduled": 0, "Monitored": 0}
for r in results:
    counts[r["status"]] += 1
print(f"  Immediate:  {counts['Immediate']:>3}  defects needing action within days")
print(f"  Scheduled:  {counts['Scheduled']:>3}  defects needing repair within 5-10 years")
print(f"  Monitored:  {counts['Monitored']:>3}  defects to recheck at next ILI")
print(f"  Total assessed: {len(results)}")

# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
with open("engineering_assessment.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=[
        "defect", "latest_year", "depth_mm", "length_mm",
        "pf_mpa", "pf_maop_ratio", "status", "action"
    ])
    w.writeheader()
    w.writerows(results)

print("\n  Saved: engineering_assessment.csv")
