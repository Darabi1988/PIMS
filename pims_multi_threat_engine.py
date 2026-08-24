"""
pims_multi_threat_engine.py
------------------------------
Builds all 9 ASME B31.8S threat categories for a segment, blending:
  - REAL engineering evidence (Pf/MAOP-derived likelihood) for the two
    threats where we actually have ILI defect data: External Corrosion
    and Third-Party/Mechanical Damage.
  - QUALITATIVE factors (coating, CP, soil, activity, terrain) for those
    same two threats when no defect evidence exists yet, and for all
    other 7 threats where ILI simply can't see the threat at all
    (SCC, manufacturing, welding, incorrect ops, weather, lightning,
    internal corrosion).

This is the fix for the "only 3 defect types = fake full coverage" gap.
"""

from pims_risk_engine import Threat, Factor

LEVEL_SCORE = {
    "Good": 20, "Fair": 50, "Poor": 80,
    "Low": 20, "Moderate": 50, "High": 80,
    "Marginal": 65,
}


def build_segment_threats(segment: dict, engineering_evidence: dict) -> list[Threat]:
    """
    engineering_evidence: {'external_corrosion': likelihood_0_100_or_None,
                             'third_party_mechanical': likelihood_0_100_or_None}
    """
    threats = []

    # ---- 1. External corrosion (blended) ----
    eng_score = engineering_evidence.get("external_corrosion")
    if eng_score is not None:
        factors = [
            Factor("ILI-derived engineering evidence", eng_score, 0.60, "defect",
                   "Worst Pf/MAOP-derived likelihood among corrosion defects in this segment"),
            Factor("Coating condition", LEVEL_SCORE[segment["coating_condition"]], 0.20, "material"),
            Factor("Cathodic protection", LEVEL_SCORE[segment["cp_condition"]], 0.20, "pipe"),
        ]
    else:
        factors = [
            Factor("Coating condition", LEVEL_SCORE[segment["coating_condition"]], 0.45, "material"),
            Factor("Cathodic protection", LEVEL_SCORE[segment["cp_condition"]], 0.35, "pipe"),
            Factor("Soil corrosivity", LEVEL_SCORE[segment["soil_corrosivity"]], 0.20, "pipe"),
        ]
    threats.append(Threat("External corrosion", "time-dependent", factors))

    # ---- 2. Internal corrosion (qualitative only -- ILI can't distinguish source) ----
    threats.append(Threat("Internal corrosion", "time-dependent", [
        Factor("Gas composition / moisture assumption", 20, 0.6, "pipe", "Assumed dry sales gas -- verify"),
        Factor("Internal monitoring coverage", 40, 0.4, "pipe", "No coupons/probes on record"),
    ]))

    # ---- 3. SCC (qualitative only) ----
    threats.append(Threat("Stress corrosion cracking (SCC)", "time-dependent", [
        Factor("Operating stress level", 55, 0.5, "pipe", "~50% SMYS -- above low-stress exclusion threshold"),
        Factor("Coating susceptibility", LEVEL_SCORE[segment["coating_condition"]], 0.5, "material"),
    ]))

    # ---- 4. Manufacturing (qualitative, low by default -- no incident history) ----
    threats.append(Threat("Manufacturing (seam/pipe body)", "resident", [
        Factor("Manufacturing incident history", 10, 1.0, "defect", "No manufacturing incidents on record"),
    ]))

    # ---- 5. Welding/fabrication (qualitative) ----
    threats.append(Threat("Welding / fabrication", "resident", [
        Factor("Construction QA record", 15, 1.0, "pipe", "Assumed radiographically inspected at construction"),
    ]))

    # ---- 6. Third-party/mechanical damage (blended) ----
    eng_score_tp = engineering_evidence.get("third_party_mechanical")
    if eng_score_tp is not None:
        factors_tp = [
            Factor("ILI-derived engineering evidence", eng_score_tp, 0.60, "defect",
                   "Worst Pf/MAOP-derived likelihood among dent/gouge defects in this segment"),
            Factor("Third-party activity level", LEVEL_SCORE[segment["third_party_activity"]], 0.40, "pipe"),
        ]
    else:
        factors_tp = [
            Factor("Third-party activity level", LEVEL_SCORE[segment["third_party_activity"]], 1.0, "pipe"),
        ]
    threats.append(Threat("Third-party / mechanical damage", "random", factors_tp))

    # ---- 7. Incorrect operations (qualitative) ----
    threats.append(Threat("Incorrect operations", "random", [
        Factor("O&M / SCADA maturity assumption", 15, 1.0, "pipe", "Assumed SCADA-monitored, documented procedures"),
    ]))

    # ---- 8. Weather / outside force (qualitative) ----
    threats.append(Threat("Weather / outside force", "random", [
        Factor("Hydrotechnical exposure", LEVEL_SCORE[segment["hydrotechnical_exposure"]], 0.5, "pipe"),
        Factor("Geotechnical exposure", LEVEL_SCORE[segment["geotechnical_exposure"]], 0.5, "pipe"),
    ]))

    # ---- 9. Lightning (qualitative, low by default) ----
    threats.append(Threat("Lightning", "random", [
        Factor("Above-ground facility exposure", 15, 1.0, "pipe", "Assumed minimal aboveground exposure"),
    ]))

    return threats
