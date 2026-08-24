"""
run_matching.py
-----------------
1. Weld-align each run pair.
2. Match findings 2020->2023 and 2023->2026.
3. Chain matches into full Integrity Defect histories.
4. Compute growth rates.
5. VALIDATE against ground truth (we know the real answer since we
   generated the synthetic data) -- this tells us if the algorithm
   actually works before we ever plug it into a real product.
"""

import csv
from collections import defaultdict
from pims_matching_engine import load_welds, load_findings, fit_linear_correction, match_runs


def section(title):
    print()
    print("=" * 66)
    print(title)
    print("=" * 66)


# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------
welds = load_welds("welds_by_run.csv")
findings = load_findings("findings.csv")

section("STAGE A: WELD ALIGNMENT")
corr_2020_to_2023 = fit_linear_correction(welds, 2020, 2023)
corr_2023_to_2026 = fit_linear_correction(welds, 2023, 2026)
print(f"  2020 -> 2023 correction:  offset={corr_2020_to_2023[0]*1000:.2f} m, scale={corr_2020_to_2023[1]:.6f}")
print(f"  2023 -> 2026 correction:  offset={corr_2023_to_2026[0]*1000:.2f} m, scale={corr_2023_to_2026[1]:.6f}")
print("  (true injected drift was ~3.2m/1.00006 and ~-2.1m/0.99994 -- compare above)")

# ---------------------------------------------------------------------------
# STAGE B: Matching, run pair by run pair
# ---------------------------------------------------------------------------
section("STAGE B: MATCHING 2020 -> 2023")
matches_20_23 = match_runs(findings[2020], findings[2023], corr_2020_to_2023)
for m in matches_20_23:
    print(f"  {m['new_finding']:>6}  <-  {str(m['matched_old_finding']):>6}   "
          f"score={m['score']:>5.1f}  [{m['status']}]")

section("STAGE B: MATCHING 2023 -> 2026")
matches_23_26 = match_runs(findings[2023], findings[2026], corr_2023_to_2026)
for m in matches_23_26:
    print(f"  {m['new_finding']:>6}  <-  {str(m['matched_old_finding']):>6}   "
          f"score={m['score']:>5.1f}  [{m['status']}]")

# ---------------------------------------------------------------------------
# Chain into Integrity Defect histories
# ---------------------------------------------------------------------------
lookup_20_23 = {m["new_finding"]: m for m in matches_20_23}
lookup_23_26 = {m["new_finding"]: m for m in matches_23_26}

findings_by_id = {}
for run_findings in findings.values():
    for f in run_findings:
        findings_by_id[f["finding_id"]] = f

# Build chains starting from every finding that has no earlier match (i.e.
# first appearance of a defect), then follow forward.
all_finding_ids = set(findings_by_id.keys())
matched_as_target = set(lookup_20_23.keys()) | set(lookup_23_26.keys())

chains = []
defect_counter = 1

# Start chains from 2020 findings (earliest possible first-appearance)
for f in findings[2020]:
    chain = {"2020": f["finding_id"]}
    # does this 2020 finding continue into 2023?
    for m in matches_20_23:
        if m["matched_old_finding"] == f["finding_id"] and m["status"] != "No Match":
            chain["2023"] = m["new_finding"]
            for m2 in matches_23_26:
                if m2["matched_old_finding"] == m["new_finding"] and m2["status"] != "No Match":
                    chain["2026"] = m2["new_finding"]
            break
    chains.append(chain)

# Findings in 2023 with no valid 2020 match = new defects (or missed-in-2020 restarts)
# BUG FIX: must only count ACCEPTED matches (Strong Match / Review Required) as
# "already represented" -- "New / No Prior Finding" and "No Match" both mean
# this 2023 finding is still an orphan and needs its own chain.
ACCEPTED = {"Strong Match", "Review Required"}
matched_2023_targets = {m["new_finding"] for m in matches_20_23 if m["status"] in ACCEPTED}
for f in findings[2023]:
    if f["finding_id"] not in matched_2023_targets:
        chain = {"2023": f["finding_id"]}
        for m2 in matches_23_26:
            if m2["matched_old_finding"] == f["finding_id"] and m2["status"] in ACCEPTED:
                chain["2026"] = m2["new_finding"]
        chains.append(chain)

# Findings in 2026 with no valid 2023 match = brand new OR a defect that
# reappears after being missed in the middle run (gap in history).
matched_2026_targets = {m["new_finding"] for m in matches_23_26 if m["status"] in ACCEPTED}
for f in findings[2026]:
    if f["finding_id"] not in matched_2026_targets:
        chains.append({"2026": f["finding_id"]})

# ---------------------------------------------------------------------------
# STAGE C (FIX): Gap-stitching -- directly match 2020-only "gap" chains
# against 2026-only "new" chains, using a DIRECT 2020->2026 weld correction.
# This closes the known limitation: a defect missed in the middle run
# (2023) was previously left as two disconnected chain fragments.
# ---------------------------------------------------------------------------
section("STAGE C: GAP-STITCHING (2020 <-> 2026 direct match)")

corr_2020_to_2026 = fit_linear_correction(welds, 2020, 2026)
print(f"  2020 -> 2026 direct correction:  offset={corr_2020_to_2026[0]*1000:.2f} m, scale={corr_2020_to_2026[1]:.6f}")

gap_chains = [c for c in chains if set(c.keys()) == {"2020"}]
new_2026_chains = [c for c in chains if set(c.keys()) == {"2026"}]

gap_findings = [findings_by_id[c["2020"]] for c in gap_chains]
new_2026_findings = [findings_by_id[c["2026"]] for c in new_2026_chains]

stitch_matches = match_runs(gap_findings, new_2026_findings, corr_2020_to_2026)

stitched_count = 0
for m in stitch_matches:
    if m["status"] in ("Strong Match", "Review Required") and m["matched_old_finding"]:
        # find the gap chain that owns this old finding, and the new chain
        # that owns this new finding, and merge them into one.
        gap_chain = next(c for c in gap_chains if c["2020"] == m["matched_old_finding"])
        new_chain = next(c for c in new_2026_chains if c["2026"] == m["new_finding"])
        gap_chain["2026"] = new_chain["2026"]
        gap_chain["_stitched"] = m["status"]  # keep a marker for transparency
        chains.remove(new_chain)  # avoid double-counting
        stitched_count += 1
        print(f"  STITCHED: {m['matched_old_finding']} (2020) <-> {m['new_finding']} (2026)  "
              f"score={m['score']}  [{m['status']}]")

print(f"\n  Total gaps closed: {stitched_count} / {len(gap_chains)} candidate gap chains")
if stitched_count < len(gap_chains):
    print(f"  Remaining {len(gap_chains) - stitched_count} gap chain(s) genuinely have no 2026 match "
          f"(likely repaired/removed, not just missed).")

# ---------------------------------------------------------------------------
# Print the final Integrity Defect table with growth
# ---------------------------------------------------------------------------
section("INTEGRITY DEFECT TABLE (chained across all 3 runs)")
print(f"  {'Defect':<8}{'2020':<8}{'2023':<8}{'2026':<8}{'Growth (mm/yr)':<16}{'Status'}")
print("  " + "-" * 62)

defect_rows = []
for chain in chains:
    d2020 = findings_by_id[chain["2020"]]["depth_mm"] if "2020" in chain else None
    d2023 = findings_by_id[chain["2023"]]["depth_mm"] if "2023" in chain else None
    d2026 = findings_by_id[chain["2026"]]["depth_mm"] if "2026" in chain else None

    depths = [(y, d) for y, d in [(2020, d2020), (2023, d2023), (2026, d2026)] if d is not None]
    if len(depths) >= 2:
        growth = (depths[-1][1] - depths[0][1]) / (depths[-1][0] - depths[0][0])
        growth_str = f"{growth:.3f}"
    else:
        growth_str = "n/a"

    if chain.get("_stitched"):
        status = f"Growing (missed 2023, {chain['_stitched']})"
    elif len(depths) == 3:
        status = "Growing" if depths[-1][1] > depths[0][1] else "Stable"
    elif "2026" not in chain and "2023" in chain:
        status = "Possibly repaired/removed"
    elif "2020" not in chain:
        status = "New"
    else:
        status = "Gap in history (no 2026 match found -- likely repaired)"

    name = f"D{defect_counter:03d}*"
    defect_counter += 1
    defect_rows.append((name, chain, growth_str, status))

    print(f"  {name:<8}{str(d2020 or '-'):<8}{str(d2023 or '-'):<8}{str(d2026 or '-'):<8}{growth_str:<16}{status}")

print("\n  (* these are algorithm-assigned IDs, unrelated to ground-truth D-numbers)")

# ---------------------------------------------------------------------------
# VALIDATE against ground truth
# ---------------------------------------------------------------------------
section("VALIDATION AGAINST GROUND TRUTH")

gt = {}
with open("ground_truth_links.csv") as f:
    for row in csv.DictReader(f):
        gt[row["finding_id"]] = row["defect_id"]

correct, wrong, total = 0, 0, 0
wrong_examples = []
for m in matches_20_23 + matches_23_26:
    if m["matched_old_finding"] is None:
        continue
    total += 1
    true_new = gt.get(m["new_finding"])
    true_old = gt.get(m["matched_old_finding"])
    if true_new == true_old and true_new != "NOISE/ARTIFACT":
        correct += 1
    else:
        wrong += 1
        wrong_examples.append((m["new_finding"], m["matched_old_finding"], true_new, true_old, m["score"]))

print(f"  Total finding-to-finding matches made: {total}")
print(f"  Correct (matches ground truth):        {correct}  ({correct/total*100:.1f}%)")
print(f"  Incorrect:                              {wrong}")
if wrong_examples:
    print("\n  Incorrect matches (for inspection):")
    for ex in wrong_examples:
        print(f"    {ex[0]} <- {ex[1]}  |  true: {ex[2]} vs {ex[3]}  |  score={ex[4]}")

# Check the noise/artifact findings specifically -- did we correctly NOT match them?
noise_findings = [fid for fid, defect in gt.items() if defect == "NOISE/ARTIFACT"]
print(f"\n  Spurious/noise findings in dataset: {noise_findings}")
noise_matched = [m for m in matches_20_23 + matches_23_26
                  if m["new_finding"] in noise_findings and m["status"] == "Strong Match"]
print(f"  Of these, incorrectly Strong-Matched to something: {len(noise_matched)}")
