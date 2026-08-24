"""
test_models_v2.py
-------------------
Same logic as test_models.py, but with a clean, organized report printed
at the end -- so the output is actually readable, not just raw prints.

Run:
    python test_models_v2.py
"""

from models import (
    Base, Organization, Pipeline, Segment, Threat, ThreatGroup,
    SegmentThreat, RiskFactor, ConsequenceFactor, compute_consequence, DataType
)
from sqlalchemy import create_engine
from sqlalchemy.orm import Session


def section(title):
    print()
    print("=" * 60)
    print(title)
    print("=" * 60)


def line(label, value, unit=""):
    print(f"  {label:<32} {value}{unit}")


# ---------------------------------------------------------------------------
# STEP 1 -- Build the empty database
# ---------------------------------------------------------------------------
engine = create_engine('sqlite:///pims_demo.db')
Base.metadata.create_all(engine)

section("STEP 1: DATABASE CREATED")
line("Tables created:", len(Base.metadata.tables))

# ---------------------------------------------------------------------------
# STEP 2 -- Enter organization, pipeline, segment
# ---------------------------------------------------------------------------
with Session(engine) as s:
    org = Organization(name='Demo Gas Co', country='US')
    pl = Pipeline(
        organization=org, name='Meadowbrook-01', service='Natural Gas',
        diameter_in=12.75, material_grade='API 5L X52', smys_psi=52000,
        wall_thickness_in=0.250, maop_psig=913, construction_year=1978
    )
    seg = Segment(
        pipeline=pl, segment_number='S-01', start_kp=0, end_kp=13.7,
        diameter_in=12.75, wall_thickness_in=0.250, maop_psig=913,
        operating_pressure_psig=730, coating_condition='Fair',
        cp_condition='Marginal', population_density='suburban', hca=True
    )
    s.add_all([org, pl, seg])
    s.flush()

    section("STEP 2: PIPELINE & SEGMENT ENTERED")
    line("Pipeline:", pl.name)
    line("Segment:", seg.segment_number)
    line("Diameter:", seg.diameter_in, " in")
    line("MAOP:", seg.maop_psig, " psig")
    line("Operating pressure:", seg.operating_pressure_psig, " psig")
    line("Coating condition:", seg.coating_condition)
    line("CP condition:", seg.cp_condition)

    # -----------------------------------------------------------------------
    # STEP 3 -- Automatic engineering calculations
    # -----------------------------------------------------------------------
    pct_smys = seg.pct_smys()
    impact_radius = seg.potential_impact_radius_ft()

    section("STEP 3: AUTOMATIC CALCULATIONS")
    line("Operating stress:", pct_smys, "% SMYS")
    line("Potential impact radius:", impact_radius, " ft")

    # -----------------------------------------------------------------------
    # STEP 4 -- Threat + risk factors
    # -----------------------------------------------------------------------
    threat = Threat(name='External corrosion', group=ThreatGroup.TIME_DEPENDENT)
    s.add(threat)
    s.flush()

    st = SegmentThreat(segment=seg, threat=threat)
    s.add(st)
    s.flush()

    factors = [
        RiskFactor(segment_threat=st, factor_name='Coating condition',
                   data_type=DataType.MATERIAL, score=60, weight=0.35),
        RiskFactor(segment_threat=st, factor_name='CP performance',
                   data_type=DataType.PIPE, score=65, weight=0.35),
        RiskFactor(segment_threat=st, factor_name='Soil corrosivity',
                   data_type=DataType.PIPE, score=55, weight=0.15),
        RiskFactor(segment_threat=st, factor_name='Prior leak history',
                   data_type=DataType.DEFECT, score=70, weight=0.15),
    ]
    s.add_all(factors)
    s.flush()

    section(f"STEP 4: RISK FACTORS -- Threat = '{threat.name}'")
    print(f"  {'Factor':<24}{'Type':<12}{'Score':<8}{'Weight':<8}{'Contribution'}")
    print("  " + "-" * 56)
    for f in factors:
        contribution = round(f.score * f.weight, 1)
        print(f"  {f.factor_name:<24}{f.data_type.value:<12}{f.score:<8}{f.weight:<8}{contribution}")

    likelihood = round(sum(f.score * f.weight for f in factors), 1)
    st.likelihood_score = likelihood

    # -----------------------------------------------------------------------
    # STEP 5 -- Consequence
    # -----------------------------------------------------------------------
    cf = ConsequenceFactor(
        segment_id=seg.id, population_score=55,
        environmental_sensitivity_score=40, product_hazard_score=70
    )
    s.add(cf)
    s.flush()

    c_score = compute_consequence(seg, cf)
    cf.computed_consequence_score = c_score
    st.consequence_score = c_score

    risk_score = round(likelihood / 100 * c_score / 100 * 100, 1)
    st.risk_score = risk_score
    risk_level = "Low" if risk_score < 20 else "Medium" if risk_score < 40 else "High"
    st.risk_level = risk_level

    s.commit()

    # -----------------------------------------------------------------------
    # FINAL SUMMARY -- the only part a real user actually needs to read
    # -----------------------------------------------------------------------
    section(f"FINAL RESULT -- Segment {seg.segment_number}")
    line("Threat:", threat.name)
    line("Likelihood score:", likelihood, " / 100")
    line("Consequence score:", c_score, " / 100")
    line("RISK SCORE:", risk_score, " / 100")
    line("RISK LEVEL:", risk_level.upper())
    print()
    print("  Saved to: pims_demo.db")
    print("=" * 60)
