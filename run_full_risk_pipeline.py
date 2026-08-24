"""
run_full_risk_pipeline.py
---------------------------
The full chain, finally connected end to end:

  Finding -> Matching -> Integrity Defect -> Growth -> Engineering
  Assessment -> [THIS STEP] -> Risk -> Priority

For each of the 36 defects:
  1. Take its real Pf/MAOP ratio (from run_engineering_assessment.py)
  2. Convert it into a likelihood score (pims_engineering_to_risk_bridge.py)
  3. Combine with ONE segment-level consequence score for MB-01
     (pims_risk_engine.py's real Section 3.2 impact-radius formula)
  4. Risk = Likelihood x Consequence  (same Section 5.2 equation used
     throughout this whole project)
"""

import csv
from run_engineering_assessment import results as engineering_results, MAOP_MPA, OD_MM
from pims_engineering_to_risk_bridge import engineering_likelihood_score
from pims_risk_engine import consequence_score, score_to_level


def section(title):
    print()
    print("=" * 90)
    print(title)
    print("=" * 90)


# ---------------------------------------------------------------------------
# Segment-level consequence for MB-01 (assumption noted -- easy to override)
# ---------------------------------------------------------------------------
DIAMETER_IN = OD_MM / 25.4                 # 24.0 in
MAOP_PSIG = MAOP_MPA * 145.038             # MPa -> psig

# ASSUMPTION: population density along MB-01 not yet in our dataset.
# Using "rural" as a documented placeholder -- swap this per real segment
# once GIS/population data is available (this is exactly the kind of
# assumption Section 4.4 requires us to track, not hide).
POPULATION_DENSITY = "rural"
HCA = False

c_score, impact_radius_ft = consequence_score(
    diameter_in=DIAMETER_IN, maop_psig=MAOP_PSIG,
    population_density=POPULATION_DENSITY, hca=HCA
)

section("SEGMENT-LEVEL CONSEQUENCE -- Pipeline MB-01")
print(f"  Diameter: {DIAMETER_IN:.1f} in   |   MAOP: {MAOP_PSIG:.0f} psig")
print(f"  Potential impact radius: {impact_radius_ft:.0f} ft")
print(f"  Population density assumption: {POPULATION_DENSITY} (HCA={HCA})  <-- verify against real GIS data")
print(f"  Consequence score: {c_score:.1f} / 100  ({score_to_level(c_score)})")

# ---------------------------------------------------------------------------
# Combine engineering likelihood with consequence -> final Risk
# ---------------------------------------------------------------------------
final_results = []
for r in engineering_results:
    likelihood = engineering_likelihood_score(r["pf_maop_ratio"])
    risk_index = round((likelihood / 100) * (c_score / 100) * 100, 1)
    final_results.append({
        "defect": r["defect"],
        "pf_maop_ratio": r["pf_maop_ratio"],
        "engineering_status": r["status"],
        "likelihood_score": likelihood,
        "likelihood_level": score_to_level(likelihood),
        "consequence_score": round(c_score, 1),
        "risk_index": risk_index,
        "risk_level": score_to_level(risk_index),
    })

final_results.sort(key=lambda r: r["risk_index"], reverse=True)

section("FINAL RISK RANKING -- ALL 36 DEFECTS")
print(f"  {'Defect':<8}{'Pf/MAOP':<10}{'Eng.Status':<12}{'Likelihood':<14}{'Consequence':<14}{'RISK':<10}Level")
print("  " + "-" * 88)
for r in final_results[:15]:
    print(f"  {r['defect']:<8}{r['pf_maop_ratio']:<10}{r['engineering_status']:<12}"
          f"{r['likelihood_score']:<14}{r['consequence_score']:<14}{r['risk_index']:<10}{r['risk_level']}")
print(f"  ... ({len(final_results)-15} more rows in the exported CSV)")

section("SUMMARY BY RISK LEVEL")
counts = {}
for r in final_results:
    counts[r["risk_level"]] = counts.get(r["risk_level"], 0) + 1
for level in ["High", "Medium", "Low"]:
    print(f"  {level:<8}: {counts.get(level, 0)}")

with open("final_risk_ranking.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=[
        "defect", "pf_maop_ratio", "engineering_status", "likelihood_score",
        "likelihood_level", "consequence_score", "risk_index", "risk_level"
    ])
    w.writeheader()
    w.writerows(final_results)

print("\n  Saved: final_risk_ranking.csv")
