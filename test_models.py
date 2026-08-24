"""
test_models.py
---------------
Run this after installing dependencies to create the database and see the
full Factor -> Likelihood -> Consequence -> Risk chain in action.

Setup (run once):
    pip install sqlalchemy

Run:
    python test_models.py
"""

from models import (
    Base, Organization, Pipeline, Segment, Threat, ThreatGroup,
    SegmentThreat, RiskFactor, ConsequenceFactor, compute_consequence, DataType
)
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

engine = create_engine('sqlite:///pims_demo.db')
Base.metadata.create_all(engine)

print("Tables created:", len(Base.metadata.tables))
for t in Base.metadata.tables:
    print(" -", t)
print()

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

    print("Segment operating stress (% SMYS):", seg.pct_smys())
    print("Potential impact radius (ft):", seg.potential_impact_radius_ft())
    print()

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

    likelihood = sum(f.score * f.weight for f in factors)
    st.likelihood_score = round(likelihood, 1)
    print("Computed likelihood score:", st.likelihood_score)

    cf = ConsequenceFactor(
        segment_id=seg.id, population_score=55,
        environmental_sensitivity_score=40, product_hazard_score=70
    )
    s.add(cf)
    s.flush()

    c_score = compute_consequence(seg, cf)
    cf.computed_consequence_score = c_score
    st.consequence_score = c_score
    print("Computed consequence score:", c_score)

    st.risk_score = round(st.likelihood_score / 100 * st.consequence_score / 100 * 100, 1)
    print("Final risk score:", st.risk_score)

    s.commit()
    print()
    print("Done. A file named pims_demo.db was created in this folder --")
    print("that's your real (tiny) working database. Delete it any time to start fresh.")
