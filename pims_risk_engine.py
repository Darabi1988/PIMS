"""
pims_risk_engine.py
--------------------
A weighted-index (semi-quantitative / "Relative" tier, per ASME B31.8S Section 5.4-5.5)
risk scoring engine for a Pipeline Integrity Management System.

Design:
  - Each of the 9 threat categories gets a LIKELIHOOD score (0-100), built from a
    weighted sum of sub-factors drawn from material data, pipe data, and defect/
    inspection data -- exactly the three data types we discussed.
  - Each segment gets ONE consequence score, derived from the potential-impact-radius
    formula (ASME B31.8S Section 3.2) combined with population/HCA exposure.
  - Risk per threat = Likelihood x Consequence (Section 5.2's core equation, applied
    to each of the 9 categories separately, then summed for total segment risk).

This mirrors the industry "index method" style (e.g. Kent/Muhlbauer) at the
Relative tier of B31.8S's four-tier risk assessment hierarchy.
"""

import math
from dataclasses import dataclass, field


# ---------------------------------------------------------------------------
# 1. LIKELIHOOD SCORING
# ---------------------------------------------------------------------------

@dataclass
class Factor:
    """One weighted input into a threat's likelihood score.

    score: 0-100, where 0 = best condition (safest), 100 = worst condition (most concerning)
    weight: fraction of the threat's total likelihood score this factor contributes (should sum to 1.0 per threat)
    data_type: 'material' | 'pipe' | 'defect'  -- for transparency/reporting only
    note: short justification, so the score stays auditable (Section 5.5 documentation requirement)
    """
    name: str
    score: float
    weight: float
    data_type: str
    note: str = ""


@dataclass
class Threat:
    name: str
    category_group: str   # 'time-dependent' | 'resident' | 'random'
    factors: list[Factor] = field(default_factory=list)

    def likelihood_score(self) -> float:
        total_weight = sum(f.weight for f in self.factors)
        if abs(total_weight - 1.0) > 0.01:
            raise ValueError(
                f"[{self.name}] factor weights sum to {total_weight:.2f}, must sum to 1.0"
            )
        return sum(f.score * f.weight for f in self.factors)


def score_to_level(score: float) -> str:
    """Convert a 0-100 numeric score into the Low/Medium/High language used
    throughout ASME B31.8S qualitative assessments."""
    if score < 33:
        return "Low"
    elif score < 66:
        return "Medium"
    else:
        return "High"


# ---------------------------------------------------------------------------
# 2. CONSEQUENCE SCORING  (ASME B31.8S Section 3.2 potential impact radius)
# ---------------------------------------------------------------------------

def potential_impact_radius_ft(diameter_in: float, maop_psig: float) -> float:
    """r = 0.69 * d * sqrt(p)   -- US units, typical natural gas (Section 3.2)"""
    return 0.69 * diameter_in * math.sqrt(maop_psig)


def consequence_score(diameter_in: float, maop_psig: float,
                       population_density: str, hca: bool) -> float:
    """
    Blend the physical impact radius with what's actually near the pipe.
    A large impact radius in an empty field still scores lower than a small
    radius next to a school -- consequence is about what's exposed, not just physics.
    """
    r = potential_impact_radius_ft(diameter_in, maop_psig)

    # Normalize radius contribution (assume ~50-600 ft is the realistic transmission-pipe range)
    radius_component = min(100, max(0, (r - 50) / (600 - 50) * 100))

    density_lookup = {"none": 0, "rural": 20, "suburban": 55, "urban": 85, "high_density": 100}
    density_component = density_lookup.get(population_density, 20)

    hca_bonus = 20 if hca else 0

    score = 0.4 * radius_component + 0.4 * density_component + 0.2 * min(100, hca_bonus * 5)
    return min(100, score), r


# ---------------------------------------------------------------------------
# 3. RISK COMBINATION
# ---------------------------------------------------------------------------

@dataclass
class RiskResult:
    threat: str
    category_group: str
    likelihood_score: float
    likelihood_level: str
    consequence_score: float
    consequence_level: str
    risk_index: float
    risk_level: str


def assess_threat(threat: Threat, c_score: float) -> RiskResult:
    p_score = threat.likelihood_score()
    risk_index = (p_score / 100) * (c_score / 100) * 100  # 0-100 scale
    return RiskResult(
        threat=threat.name,
        category_group=threat.category_group,
        likelihood_score=round(p_score, 1),
        likelihood_level=score_to_level(p_score),
        consequence_score=round(c_score, 1),
        consequence_level=score_to_level(c_score),
        risk_index=round(risk_index, 1),
        risk_level=score_to_level(risk_index),
    )


def assess_segment(threats: list[Threat], diameter_in: float, maop_psig: float,
                    population_density: str, hca: bool) -> list[RiskResult]:
    c_score, r_ft = consequence_score(diameter_in, maop_psig, population_density, hca)
    results = [assess_threat(t, c_score) for t in threats]
    results.sort(key=lambda r: r.risk_index, reverse=True)
    return results, c_score, r_ft
