"""
run_data_quality_check.py
-----------------------------
Validates findings.csv, AND deliberately injects a handful of broken rows
(the same way we injected noise/edge cases into the original dataset) to
prove the validator actually catches real problems -- not just that it
runs without crashing.
"""

import csv
from pims_data_quality import validate_dataset, WALL_THICKNESS_MM


def section(title):
    print()
    print("=" * 90)
    print(title)
    print("=" * 90)


# ---------------------------------------------------------------------------
# Load real findings
# ---------------------------------------------------------------------------
with open("findings.csv") as f:
    real_rows = list(csv.DictReader(f))

# ---------------------------------------------------------------------------
# Inject deliberately broken rows -- simulating a bad vendor export
# ---------------------------------------------------------------------------
broken_rows = [
    {"finding_id": "BAD1", "run": "2026", "kp": "45.0", "orientation_deg": "180",
     "type": "Metal Loss", "depth_mm": "125.0", "length_mm": "80", "width_mm": "30"},  # depth > WT
    {"finding_id": "BAD2", "run": "2026", "kp": "50.0", "orientation_deg": "90",
     "type": "Metal Loss", "depth_mm": "-2.0", "length_mm": "60", "width_mm": "25"},   # negative depth
    {"finding_id": "BAD3", "run": "2026", "kp": "60.0", "orientation_deg": "400",
     "type": "Metal Loss", "depth_mm": "3.0", "length_mm": "70", "width_mm": "28"},    # bad orientation
    {"finding_id": "BAD4", "run": "2026", "kp": "70.0", "orientation_deg": "120",
     "type": "UFO Strike", "depth_mm": "3.5", "length_mm": "65", "width_mm": "22"},    # unknown type
    {"finding_id": "BAD5", "run": "2026", "kp": "150.0", "orientation_deg": "200",
     "type": "Dent", "depth_mm": "2.0", "length_mm": "40", "width_mm": "20"},          # KP out of range
    {"finding_id": "NEAR_CRITICAL", "run": "2026", "kp": "35.0", "orientation_deg": "45",
     "type": "Metal Loss", "depth_mm": "8.5", "length_mm": "90", "width_mm": "30"},    # valid but 89% WT -- should FLAG
]

all_rows = real_rows + broken_rows

section(f"DATA QUALITY CHECK  (wall thickness = {WALL_THICKNESS_MM} mm)")
print(f"  Input: {len(real_rows)} real findings + {len(broken_rows)} deliberately broken test rows = {len(all_rows)} total")

clean, rejected, flagged = validate_dataset(all_rows)

print(f"\n  Clean (passed):    {len(clean)}")
print(f"  Rejected (unusable): {len(rejected)}")
print(f"  Flagged (usable, needs review): {len(flagged)}")

section("REJECTED ROWS")
for row, reasons in rejected:
    print(f"  {row['finding_id']}:")
    for r in reasons:
        print(f"      - {r}")

section("FLAGGED ROWS")
for row, reasons in flagged:
    print(f"  {row['finding_id']}:")
    for r in reasons:
        print(f"      - {r}")

# ---------------------------------------------------------------------------
# Prove the checker did its job correctly against known expectations
# ---------------------------------------------------------------------------
section("SELF-CHECK")
rejected_ids = {row["finding_id"] for row, _ in rejected}
expected_rejects = {"BAD1", "BAD2", "BAD3", "BAD4", "BAD5"}
flagged_ids = {row["finding_id"] for row, _ in flagged}

print(f"  Expected rejects {expected_rejects} -> got {rejected_ids}")
print(f"  Match: {rejected_ids == expected_rejects}")
print(f"  NEAR_CRITICAL correctly flagged (not rejected): {'NEAR_CRITICAL' in flagged_ids}")
print(f"  All {len(real_rows)} real findings passed clean: {len(clean) - 1 == len(real_rows)}")  # -1 for NEAR_CRITICAL flagged-but-clean

# ---------------------------------------------------------------------------
# Write the clean dataset back out -- this is what actually feeds matching
# ---------------------------------------------------------------------------
with open("findings_validated.csv", "w", newline="") as f:
    fieldnames = ["finding_id", "run", "kp", "orientation_deg", "type", "depth_mm", "length_mm", "width_mm"]
    w = csv.DictWriter(f, fieldnames=fieldnames)
    w.writeheader()
    # only write back the REAL clean rows (excludes our injected test rows)
    real_ids = {r["finding_id"] for r in real_rows}
    for row in clean:
        if row["finding_id"] in real_ids:
            w.writerow(row)

print("\n  Saved: findings_validated.csv (real, clean data only -- test rows excluded)")
