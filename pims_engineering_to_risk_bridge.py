"""
pims_engineering_to_risk_bridge.py
------------------------------------
Converts a defect's Pf/MAOP ratio (real, measured engineering evidence)
into a 0-100 likelihood score compatible with pims_risk_engine.py.

Why this mapping makes sense:
  - A ratio near 1.0 means the defect could fail at MAOP itself -> maximum
    likelihood concern (score near 100).
  - A ratio near/above ~2.3 (this pipeline's undamaged baseline strength
    ratio) means negligible defect-driven risk -> score near 0.
  - The curve is intentionally linear and smooth, not a hard step function,
    so two defects just barely on either side of the Immediate/Scheduled
    boundary don't get wildly different scores -- exactly the kind of
    cliff-edge behavior a real risk model should avoid.

This is a genuinely stronger likelihood input than a qualitative SME guess
(coating condition = "Fair", etc.) because it's derived from real inspection
measurements -- but it can still be blended with qualitative environmental
factors (soil, CP, third-party activity) if/when that data exists per
segment.
"""


def engineering_likelihood_score(pf_maop_ratio: float) -> float:
    score = 100 - (pf_maop_ratio - 1.0) * 100
    return round(max(0, min(100, score)), 1)
