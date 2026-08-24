import pandas as pd
from pims_risk_engine import assess_segment
from meadowbrook_data import SEGMENT, THREATS

results, c_score, r_ft = assess_segment(
    THREATS,
    diameter_in=SEGMENT["diameter_in"],
    maop_psig=SEGMENT["maop_psig"],
    population_density=SEGMENT["population_density"],
    hca=SEGMENT["hca"],
)

print(f"Segment: {SEGMENT['segment_id']}")
print(f"Operating stress: {SEGMENT['pct_smys']}% SMYS")
print(f"Potential impact radius: {r_ft:.0f} ft   |   Consequence score: {c_score:.1f}/100\n")

df = pd.DataFrame([{
    "Threat": r.threat,
    "Group": r.category_group,
    "Likelihood": f"{r.likelihood_score} ({r.likelihood_level})",
    "Consequence": f"{r.consequence_score} ({r.consequence_level})",
    "Risk Index": r.risk_index,
    "Risk Level": r.risk_level,
} for r in results])

print(df.to_string(index=False))

df.to_csv("/mnt/user-data/outputs/meadowbrook_risk_scores.csv", index=False)
print("\nSaved: meadowbrook_risk_scores.csv")
