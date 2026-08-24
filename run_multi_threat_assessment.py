"""
run_multi_threat_assessment.py
---------------------------------
For each of MB-01's 5 segments:
  1. Find the worst engineering-derived likelihood among defects in that
     segment, split by threat channel (corrosion vs mechanical damage).
  2. Build all 9 threats using pims_multi_threat_engine (blended where we
     have evidence, qualitative where we don't).
  3. Compute per-segment consequence (real Section 3.2 formula).
  4. Risk = Likelihood x Consequence, per threat, summed per segment.

This restores full 9-threat B31.8S coverage to MB-01, closing the gap
where we were only looking at what ILI happens to see.
"""

import csv
from run_matching import chains, findings_by_id
from pims_engineering_assessment import predicted_failure_pressure, classify_response
from pims_engineering_to_risk_bridge import engineering_likelihood_score
from pims_segments import SEGMENTS, segment_for_kp
from pims_multi_threat_engine import build_segment_threats
from pims_risk_engine import assess_threat, consequence_score, score_to_level

OD_MM = 609.6
MAOP_MPA = 7.0
DIAMETER_IN = OD_MM / 25.4
MAOP_PSIG = MAOP_MPA * 145.038


def section(title):
    print()
    print("=" * 100)
    print(title)
    print("=" * 100)


# ---------------------------------------------------------------------------
# Step 1: recover KP + type + engineering likelihood for every defect
# ---------------------------------------------------------------------------
defect_records = []
for i, chain in enumerate(chains, start=1):
    latest_year = next((y for y in ("2026", "2023", "2020") if y in chain), None)
    if latest_year is None:
        continue
    f = findings_by_id[chain[latest_year]]
    pf = predicted_failure_pressure(f["depth_mm"], f["length_mm"])
    ratio, status, _ = classify_response(pf)
    likelihood = engineering_likelihood_score(ratio)
    defect_records.append({
        "defect": f"D{i:03d}", "kp": f["kp"], "type": f["type"],
        "likelihood": likelihood, "ratio": ratio,
    })

# ---------------------------------------------------------------------------
# Step 2: aggregate worst engineering evidence per segment per channel
# ---------------------------------------------------------------------------
CORROSION_TYPES = {"Metal Loss"}
MECHANICAL_TYPES = {"Dent", "Gouge"}

segment_evidence = {seg["segment_id"]: {"external_corrosion": None, "third_party_mechanical": None}
                     for seg in SEGMENTS}

for d in defect_records:
    seg = segment_for_kp(d["kp"])
    sid = seg["segment_id"]
    if d["type"] in CORROSION_TYPES:
        cur = segment_evidence[sid]["external_corrosion"]
        if cur is None or d["likelihood"] > cur:
            segment_evidence[sid]["external_corrosion"] = d["likelihood"]
    elif d["type"] in MECHANICAL_TYPES:
        cur = segment_evidence[sid]["third_party_mechanical"]
        if cur is None or d["likelihood"] > cur:
            segment_evidence[sid]["third_party_mechanical"] = d["likelihood"]

# ---------------------------------------------------------------------------
# Step 3: assess all 9 threats per segment
# ---------------------------------------------------------------------------
section("PER-SEGMENT 9-THREAT ASSESSMENT -- Pipeline MB-01")

all_rows = []
segment_totals = []

for seg in SEGMENTS:
    sid = seg["segment_id"]
    evidence = segment_evidence[sid]
    threats = build_segment_threats(seg, evidence)

    c_score, r_ft = consequence_score(
        diameter_in=DIAMETER_IN, maop_psig=MAOP_PSIG,
        population_density=seg["population_density"], hca=seg["hca"]
    )

    print(f"\n  Segment {sid}  (KP {seg['kp_start']}-{seg['kp_end']})  "
          f"|  Consequence: {c_score:.1f}/100 ({score_to_level(c_score)})  "
          f"|  Population: {seg['population_density']}  HCA: {seg['hca']}")
    print(f"  {'Threat':<32}{'Likelihood':<14}{'Evidence source':<20}Risk")
    print("  " + "-" * 84)

    seg_total_risk = 0
    for t in threats:
        result = assess_threat(t, c_score)
        has_eng = any(f.data_type == "defect" for f in t.factors)
        source = "ILI + qualitative" if has_eng else "qualitative only"
        print(f"  {t.name:<32}{result.likelihood_score:<8}({result.likelihood_level:<6}){source:<20}"
              f"{result.risk_index} ({result.risk_level})")
        seg_total_risk += result.risk_index
        all_rows.append({
            "segment": sid, "threat": t.name,
            "likelihood_score": result.likelihood_score, "likelihood_level": result.likelihood_level,
            "consequence_score": result.consequence_score, "risk_index": result.risk_index,
            "risk_level": result.risk_level, "evidence_source": source,
        })

    segment_totals.append({"segment": sid, "total_risk": round(seg_total_risk, 1),
                            "kp_range": f"{seg['kp_start']}-{seg['kp_end']}"})

# ---------------------------------------------------------------------------
# Segment ranking
# ---------------------------------------------------------------------------
section("SEGMENT RISK RANKING (sum of all 9 threats)")
segment_totals.sort(key=lambda s: s["total_risk"], reverse=True)
for s in segment_totals:
    print(f"  {s['segment']}  (KP {s['kp_range']})   total risk = {s['total_risk']}")

with open("multi_threat_assessment.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=[
        "segment", "threat", "likelihood_score", "likelihood_level",
        "consequence_score", "risk_index", "risk_level", "evidence_source"
    ])
    w.writeheader()
    w.writerows(all_rows)

print("\n  Saved: multi_threat_assessment.csv  (45 rows: 5 segments x 9 threats)")
