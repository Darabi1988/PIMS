"""
meadowbrook_data.py
--------------------
The Meadowbrook Lateral segment (same hypothetical segment from the sample
Integrity Management Plan) expressed as structured, weighted risk factors.

Each threat's likelihood is built from material / pipe / defect data,
matching exactly the breakdown we discussed conceptually -- now made explicit
and auditable.
"""

from pims_risk_engine import Threat, Factor

SEGMENT = {
    "segment_id": "ML-01 (Meadowbrook Lateral)",
    "diameter_in": 12.75,
    "wall_thickness_in": 0.250,
    "maop_psig": 913,
    "operating_pressure_psig": 730,
    "smys_psi": 52000,
    "population_density": "suburban",   # transitioning Class 1 -> Class 3 near MP 6.0-8.5
    "hca": True,
}

# Operating stress % SMYS, calculated the same way as in the sample plan
hoop_stress = SEGMENT["operating_pressure_psig"] * SEGMENT["diameter_in"] / (2 * SEGMENT["wall_thickness_in"])
SEGMENT["pct_smys"] = round(hoop_stress / SEGMENT["smys_psi"] * 100, 1)


THREATS = [

    Threat("External corrosion", "time-dependent", [
        Factor("Coating condition", 60, 0.35, "material", "Fair per 2024 CIS survey"),
        Factor("Cathodic protection performance", 65, 0.35, "pipe", "One sub-section below -850mV criterion"),
        Factor("Soil corrosivity", 55, 0.15, "pipe", "Moderately corrosive clay/loam"),
        Factor("Prior leak/defect history", 70, 0.15, "defect", "One repaired external-corrosion leak, 2005"),
    ]),

    Threat("Internal corrosion", "time-dependent", [
        Factor("Gas composition / moisture history", 15, 0.5, "pipe", "Dry sales-quality gas, no free-water history"),
        Factor("Internal corrosion monitoring coverage", 25, 0.3, "pipe", "No coupons/probes installed yet"),
        Factor("Prior defect history", 10, 0.2, "defect", "No internal corrosion ever recorded"),
    ]),

    Threat("Stress corrosion cracking (SCC)", "time-dependent", [
        Factor("Operating stress level", 45, 0.4, "pipe", f"{SEGMENT['pct_smys']}% SMYS -- above 20% low-stress exclusion threshold"),
        Factor("Coating type susceptibility", 30, 0.3, "material", "Extruded PE, lower SCC susceptibility than tape coatings"),
        Factor("Prior history (this + comparable segments)", 10, 0.3, "defect", "No SCC history on this or comparable segments"),
    ]),

    Threat("Manufacturing (seam/pipe body)", "resident", [
        Factor("Seam type risk", 20, 0.6, "material", "DSAW -- lower-risk seam type vs. low-freq ERW"),
        Factor("Manufacturing incident history", 10, 0.4, "defect", "No manufacturing-related incidents on record"),
    ]),

    Threat("Welding / fabrication", "resident", [
        Factor("Construction QA/inspection record", 15, 0.5, "pipe", "Girth welds radiographically inspected at construction"),
        Factor("Weld failure history", 10, 0.5, "defect", "No weld failures on record"),
    ]),

    Threat("Third-party / mechanical damage", "random", [
        Factor("Nearby excavation / construction activity", 85, 0.4, "pipe", "Active residential/utility construction MP 6.0-8.5"),
        Factor("Depth of cover adequacy", 55, 0.25, "pipe", "Not recently surveyed"),
        Factor("Near-miss / damage history", 75, 0.35, "defect", "One excavation near-miss reported 2023"),
    ]),

    Threat("Incorrect operations", "random", [
        Factor("O&M procedure maturity", 15, 0.4, "pipe", "Documented O&M procedures in place"),
        Factor("SCADA / control coverage", 10, 0.3, "pipe", "Fully SCADA-monitored"),
        Factor("Operational incident history", 10, 0.3, "defect", "No incidents on record"),
    ]),

    Threat("Weather / outside force", "random", [
        Factor("Hydrotechnical exposure", 55, 0.6, "pipe", "Crosses Meadow Creek at MP 4.2, moderate flood/scour risk"),
        Factor("Geotechnical exposure", 15, 0.4, "pipe", "No seismic or subsidence concern in area"),
    ]),

    Threat("Lightning", "random", [
        Factor("Above-ground facility exposure", 15, 1.0, "pipe", "One valve site, standard grounding/protection"),
    ]),
]
