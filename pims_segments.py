"""
pims_segments.py
-------------------
Divides MB-01 (100 km) into 5 logical segments, each with the qualitative
attributes needed to assess ALL 9 threat categories -- not just the ones
visible in ILI data (corrosion, mechanical damage). This restores the
full B31.8S threat taxonomy to the MB-01 pipeline, matching what we
originally did for Meadowbrook.

Segment boundaries and attributes are illustrative/synthetic, documented
as such -- exactly the kind of assumption that must be tracked, not hidden.
"""

SEGMENTS = [
    {
        "segment_id": "S01",
        "kp_start": 0, "kp_end": 20,
        "coating_condition": "Good",
        "cp_condition": "Good",
        "soil_corrosivity": "Low",
        "third_party_activity": "Low",       # rural, minimal excavation
        "population_density": "rural",
        "hca": False,
        "hydrotechnical_exposure": "Low",
        "geotechnical_exposure": "Low",
    },
    {
        "segment_id": "S02",
        "kp_start": 20, "kp_end": 40,
        "coating_condition": "Fair",
        "cp_condition": "Marginal",
        "soil_corrosivity": "Moderate",
        "third_party_activity": "Moderate",
        "population_density": "rural",
        "hca": False,
        "hydrotechnical_exposure": "Moderate",  # crosses a river
        "geotechnical_exposure": "Low",
    },
    {
        "segment_id": "S03",
        "kp_start": 40, "kp_end": 60,
        "coating_condition": "Fair",
        "cp_condition": "Good",
        "soil_corrosivity": "Moderate",
        "third_party_activity": "High",        # approaches a town
        "population_density": "suburban",
        "hca": True,
        "hydrotechnical_exposure": "Low",
        "geotechnical_exposure": "Low",
    },
    {
        "segment_id": "S04",
        "kp_start": 60, "kp_end": 80,
        "coating_condition": "Poor",
        "cp_condition": "Marginal",
        "soil_corrosivity": "High",
        "third_party_activity": "Moderate",
        "population_density": "rural",
        "hca": False,
        "hydrotechnical_exposure": "Low",
        "geotechnical_exposure": "Moderate",   # hilly terrain
    },
    {
        "segment_id": "S05",
        "kp_start": 80, "kp_end": 100,
        "coating_condition": "Good",
        "cp_condition": "Good",
        "soil_corrosivity": "Low",
        "third_party_activity": "Low",
        "population_density": "rural",
        "hca": False,
        "hydrotechnical_exposure": "Low",
        "geotechnical_exposure": "Low",
    },
]


def segment_for_kp(kp: float):
    for seg in SEGMENTS:
        if seg["kp_start"] <= kp < seg["kp_end"]:
            return seg
    return SEGMENTS[-1]  # kp == 100 edge case
