"""
pims_engineering_assessment.py
--------------------------------
Computes Predicted Failure Pressure (Pf) for each Integrity Defect using the
Modified B31G method (the "0.85dL" method), the industry-standard approach
referenced throughout ASME B31.8S Section 7.

Pf = (2 * t * S_flow / D) * [(1 - 0.85*(d/t)) / (1 - 0.85*(d/t)/M)]

where M (Folias bulging factor) accounts for how defect length affects
strength:
  z = L^2 / (D * t)
  M = sqrt(1 + 0.6275*z - 0.003375*z^2)   if z <= 50
  M = 0.032*z + 3.3                        if z > 50

Then classifies the response per Section 7 logic (Pf / MAOP ratio), using
the maximum-stress-level band from Table 5.6.1-1 that matches this
pipeline's actual operating stress.
"""

import math

# ---------------------------------------------------------------------------
# Pipeline MB-01 physical data (from earlier conversation)
# ---------------------------------------------------------------------------
OD_MM = 609.6          # 24 in
WT_MM = 9.5             # wall thickness
SMYS_MPA = 448.2        # API 5L X65 = 65,000 psi
MAOP_MPA = 7.0           # 70 bar
FLOW_STRESS_MARGIN_MPA = 68.9   # +10,000 psi, standard Modified B31G convention

S_FLOW = SMYS_MPA + FLOW_STRESS_MARGIN_MPA

# Operating stress level, used to pick the correct response-window band
_hoop_stress = MAOP_MPA * OD_MM / (2 * WT_MM)
PCT_SMYS = round(_hoop_stress / SMYS_MPA * 100, 1)


def folias_factor(length_mm, diameter_mm, wall_thickness_mm):
    z = (length_mm ** 2) / (diameter_mm * wall_thickness_mm)
    if z <= 50:
        return math.sqrt(1 + 0.6275 * z - 0.003375 * z ** 2)
    else:
        return 0.032 * z + 3.3


def predicted_failure_pressure(depth_mm, length_mm,
                                t=WT_MM, d_out=OD_MM, s_flow=S_FLOW):
    """Modified B31G (0.85dL method). Returns Pf in MPa."""
    d_over_t = depth_mm / t
    if d_over_t >= 1.0:
        return 0.0  # through-wall, no residual strength
    m = folias_factor(length_mm, d_out, t)
    numerator = 1 - 0.85 * d_over_t
    denominator = 1 - (0.85 * d_over_t / m)
    pf = (2 * t * s_flow / d_out) * (numerator / denominator)
    return round(pf, 2)


def classify_response(pf_mpa, maop_mpa=MAOP_MPA, pct_smys=PCT_SMYS):
    """
    Classification per ASME B31.8S Section 7, using the >50% SMYS band
    from Table 5.6.1-1 (this pipeline's actual operating stress level).
    """
    ratio = pf_mpa / maop_mpa if maop_mpa else 0

    if ratio <= 1.10:
        return ratio, "Immediate", "Examine/repair within days, or reduce pressure now"
    elif pct_smys > 50:
        if ratio <= 1.25:
            return ratio, "Scheduled", "Repair within 5 years (high-stress band)"
        elif ratio <= 1.39:
            return ratio, "Scheduled", "Repair within 10 years (high-stress band)"
        else:
            return ratio, "Monitored", "Reassess at next scheduled ILI run"
    else:
        # 30-50% or <30% SMYS bands allow longer windows -- not this
        # pipeline's case (kept here for completeness / reuse).
        if ratio <= 1.39:
            return ratio, "Scheduled", "Repair within 10 years (moderate-stress band)"
        elif ratio <= 2.20:
            return ratio, "Scheduled", "Repair within 15-20 years (low-stress band)"
        else:
            return ratio, "Monitored", "Reassess at next scheduled ILI run"
