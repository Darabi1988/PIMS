"""
pims_ili_dataset.py
---------------------
Generates a realistic synthetic ILI dataset for pipeline MB-01:
  - 100 km pipeline, 3 ILI runs (2020, 2023, 2026)
  - ~125 girth welds (fixed physical reference points)
  - 30 ground-truth defects with different behaviors:
      - 24 normal defects, visible in all 3 runs, growing at different rates
      - 3 defects with a MISSED detection in the middle run (tool POD miss)
      - 2 genuinely NEW defects (first appear in 2023 or 2026)
      - 1 defect that gets REPAIRED after 2023 (disappears in 2026)
  - Realistic measurement noise:
      - odometer/tool KP drift per run (systematic + random)
      - clock/orientation measurement noise
      - depth/length/width measurement noise

Ground truth (which finding = which real defect) is saved separately so we
can score the matching algorithm's accuracy afterward -- the matching
algorithm itself never sees this file.
"""

import random
import csv
import math

random.seed(42)

PIPELINE_LENGTH_KM = 100.0
RUNS = [2020, 2023, 2026]

# ---------------------------------------------------------------------------
# 1. Welds -- fixed physical reference points, ~800 m apart
# ---------------------------------------------------------------------------
weld_true_kps = []
kp = 0.0
while kp < PIPELINE_LENGTH_KM:
    kp += random.uniform(0.6, 1.0)  # 600-1000 m spacing
    if kp < PIPELINE_LENGTH_KM:
        weld_true_kps.append(round(kp, 4))

# Per-run systematic odometer drift: each run has its own tiny scale error
# and offset (this is what makes raw KP comparison across runs unreliable).
RUN_DRIFT = {
    2020: {"scale": 1.0000, "offset_m": 0.0},
    2023: {"scale": 1.00006, "offset_m": 3.2},   # ~6 ppm stretch + 3.2 m offset
    2026: {"scale": 0.99994, "offset_m": -2.1},  # ~-6 ppm + -2.1 m offset
}


def apply_drift(true_kp_km, run):
    d = RUN_DRIFT[run]
    drifted_km = true_kp_km * d["scale"] + d["offset_m"] / 1000.0
    noise_m = random.gauss(0, 0.4)  # weld measurement noise, ~0.4 m std dev
    return round(drifted_km + noise_m / 1000.0, 4)


welds_rows = []
for i, true_kp in enumerate(weld_true_kps, start=1):
    for run in RUNS:
        welds_rows.append({
            "weld_seq": i,
            "run": run,
            "recorded_kp": apply_drift(true_kp, run),
        })

with open("welds_by_run.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["weld_seq", "run", "recorded_kp"])
    w.writeheader()
    w.writerows(welds_rows)

# ---------------------------------------------------------------------------
# 2. Ground-truth defects
# ---------------------------------------------------------------------------
defect_types = ["Metal Loss", "Dent", "Gouge"]

defects = []
for i in range(1, 31):
    true_kp = round(random.uniform(2, 98), 3)
    orientation = round(random.uniform(0, 360), 1)
    dtype = random.choices(defect_types, weights=[0.7, 0.2, 0.1])[0]
    initial_depth = round(random.uniform(1.5, 4.0), 2)   # mm, as first detected
    growth_rate = round(random.choice([
        random.uniform(0.02, 0.08),   # slow/stable
        random.uniform(0.15, 0.25),   # moderate
        random.uniform(0.35, 0.55),   # fast
    ]), 3)
    length0 = round(random.uniform(40, 150), 1)
    width0 = round(random.uniform(15, 45), 1)

    defects.append({
        "defect_id": f"D{i:03d}",
        "true_kp": true_kp,
        "orientation": orientation,
        "type": dtype,
        "initial_depth": initial_depth,
        "growth_rate_mm_yr": growth_rate,
        "length0": length0,
        "width0": width0,
    })

# Assign special behaviors to specific defects
missed_middle_run = {"D005", "D014", "D020"}       # tool POD miss in 2023
new_defects = {"D027": 2026, "D028": 2023}          # first appear later
repaired_after_2023 = {"D010"}                      # gone by 2026

# ---------------------------------------------------------------------------
# 3. Generate findings per defect per run, with measurement noise
# ---------------------------------------------------------------------------
findings = []
finding_counter = 1
ground_truth_links = []  # finding_id -> defect_id, for scoring later

for d in defects:
    did = d["defect_id"]
    first_seen = new_defects.get(did, 2020)

    for run in RUNS:
        if run < first_seen:
            continue
        if did in missed_middle_run and run == 2023:
            continue
        if did in repaired_after_2023 and run == 2026:
            continue

        years_since_first = run - max(first_seen, 2020)
        depth = d["initial_depth"] + d["growth_rate_mm_yr"] * years_since_first
        depth += random.gauss(0, 0.08)  # measurement noise
        length = d["length0"] + years_since_first * random.uniform(0.5, 2.0) + random.gauss(0, 2)
        width = d["width0"] + years_since_first * random.uniform(0.2, 1.0) + random.gauss(0, 1)
        orientation_measured = (d["orientation"] + random.gauss(0, 2.5)) % 360
        recorded_kp = apply_drift(d["true_kp"], run)

        fid = f"F{finding_counter:04d}"
        finding_counter += 1
        findings.append({
            "finding_id": fid,
            "run": run,
            "kp": recorded_kp,
            "orientation_deg": round(orientation_measured, 1),
            "type": d["type"],
            "depth_mm": round(max(depth, 0.3), 2),
            "length_mm": round(max(length, 5), 1),
            "width_mm": round(max(width, 5), 1),
        })
        ground_truth_links.append({"finding_id": fid, "defect_id": did})

# Add a couple of pure noise / spurious findings (tool artifacts) -- appear
# in exactly one run, no real underlying defect. Good "should NOT match
# anything" test cases.
for _ in range(3):
    run = random.choice(RUNS)
    fake_kp = round(random.uniform(2, 98), 3)
    fid = f"F{finding_counter:04d}"
    finding_counter += 1
    findings.append({
        "finding_id": fid,
        "run": run,
        "kp": apply_drift(fake_kp, run),
        "orientation_deg": round(random.uniform(0, 360), 1),
        "type": random.choice(defect_types),
        "depth_mm": round(random.uniform(1.0, 2.0), 2),
        "length_mm": round(random.uniform(30, 60), 1),
        "width_mm": round(random.uniform(15, 30), 1),
    })
    ground_truth_links.append({"finding_id": fid, "defect_id": "NOISE/ARTIFACT"})

with open("findings.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=[
        "finding_id", "run", "kp", "orientation_deg", "type", "depth_mm", "length_mm", "width_mm"
    ])
    w.writeheader()
    w.writerows(findings)

with open("ground_truth_links.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["finding_id", "defect_id"])
    w.writeheader()
    w.writerows(ground_truth_links)

print(f"Welds: {len(weld_true_kps)} physical welds x {len(RUNS)} runs = {len(welds_rows)} rows")
print(f"Defects: {len(defects)} ground-truth defects")
print(f"Findings: {len(findings)} total observations")
print(f"  - {len(missed_middle_run)} defects with a missed detection in 2023")
print(f"  - {len(new_defects)} genuinely new defects")
print(f"  - {len(repaired_after_2023)} defect repaired (disappears after 2023)")
print(f"  - 3 spurious/noise findings (should match nothing)")
print("Saved: welds_by_run.csv, findings.csv, ground_truth_links.csv")
