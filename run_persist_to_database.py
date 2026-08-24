"""
run_persist_to_database.py
------------------------------
Takes EVERYTHING we've built so far (matching results, engineering
assessment, 9-threat risk assessment) and writes it into a real database
using models.py -- replacing the CSV-file approach with persistent,
queryable, auditable storage.

What gets written:
  - 1 Organization, 1 Pipeline (MB-01)
  - 5 Segments (from pims_segments.py)
  - 9 Threats (master list)
  - 45 SegmentThreat rows (5 segments x 9 threats), each with real
    likelihood/consequence/risk scores
  - ~140 RiskFactor rows (every individual factor that went into every
    SegmentThreat's likelihood -- fully auditable, per Section 5.5)
  - 5 ConsequenceFactor rows
  - 36 Defect rows (every matched ILI defect, linked to its segment)
  - AuditLog rows recording that this assessment run happened, when, and
    from what source data

This is the same data we've been printing to console and CSV all along --
now it actually persists and can be queried back.
"""

from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from models import (
    Base, Organization, Pipeline, Segment, Threat as ThreatModel, ThreatGroup,
    SegmentThreat, RiskFactor, ConsequenceFactor, Defect, Inspection,
    IntegrityAction, AuditLog, DataType, compute_consequence
)

from run_matching import chains, findings_by_id
from pims_engineering_assessment import predicted_failure_pressure, classify_response
from pims_engineering_to_risk_bridge import engineering_likelihood_score
from pims_segments import SEGMENTS as SEGMENT_DEFS, segment_for_kp
from pims_multi_threat_engine import build_segment_threats
from pims_risk_engine import assess_threat, consequence_score as calc_consequence_score

OD_MM = 609.6
WT_MM = 9.5
MAOP_MPA = 7.0
SMYS_MPA = 448.2
DIAMETER_IN = OD_MM / 25.4
MAOP_PSIG = MAOP_MPA * 145.038

GROUP_MAP = {
    "External corrosion": ThreatGroup.TIME_DEPENDENT,
    "Internal corrosion": ThreatGroup.TIME_DEPENDENT,
    "Stress corrosion cracking (SCC)": ThreatGroup.TIME_DEPENDENT,
    "Manufacturing (seam/pipe body)": ThreatGroup.RESIDENT,
    "Welding / fabrication": ThreatGroup.RESIDENT,
    "Third-party / mechanical damage": ThreatGroup.RANDOM,
    "Incorrect operations": ThreatGroup.RANDOM,
    "Weather / outside force": ThreatGroup.RANDOM,
    "Lightning": ThreatGroup.RANDOM,
}


def section(title):
    print()
    print("=" * 90)
    print(title)
    print("=" * 90)


# ---------------------------------------------------------------------------
# 0. Set up database
# ---------------------------------------------------------------------------
# This script rebuilds the full assessment from scratch every time it runs,
# so we drop and recreate all tables first -- otherwise re-running it hits
# UNIQUE constraint errors (e.g. inserting "External corrosion" into
# threats.name a second time) because the old data is still there.
engine = create_engine("sqlite:///pims.db")
Base.metadata.drop_all(engine)
Base.metadata.create_all(engine)

section("DATABASE INITIALIZED")
print("  File: pims.db")
print(f"  Tables: {len(Base.metadata.tables)}")

with Session(engine) as s:

    # -----------------------------------------------------------------------
    # 1. Organization + Pipeline
    # -----------------------------------------------------------------------
    org = Organization(name="Demo Gas Co", country="US")
    pipeline = Pipeline(
        organization=org, name="MB-01", pipeline_number="MB-01",
        service="Natural Gas", diameter_in=DIAMETER_IN,
        material_grade="API 5L X65", smys_psi=SMYS_MPA * 145.038,
        wall_thickness_in=WT_MM / 25.4, maop_psig=MAOP_PSIG,
        construction_year=1998,
    )
    s.add_all([org, pipeline])
    s.flush()

    # -----------------------------------------------------------------------
    # 2. Threat master list
    # -----------------------------------------------------------------------
    threat_objs = {}
    for name, group in GROUP_MAP.items():
        t = ThreatModel(name=name, group=group)
        s.add(t)
        threat_objs[name] = t
    s.flush()

    # -----------------------------------------------------------------------
    # 3. Recover defect KP/type/engineering-likelihood (same as before)
    # -----------------------------------------------------------------------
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
            "defect_num": i, "kp": f["kp"], "type": f["type"],
            "depth": f["depth_mm"], "length": f["length_mm"], "width": f["width_mm"],
            "pf": pf, "ratio": ratio, "status": status, "likelihood": likelihood,
        })

    CORROSION_TYPES = {"Metal Loss"}
    MECHANICAL_TYPES = {"Dent", "Gouge"}

    # -----------------------------------------------------------------------
    # 4. Segments, defects, threats, risk factors -- all persisted
    # -----------------------------------------------------------------------
    segment_objs = {}
    for sd in SEGMENT_DEFS:
        seg = Segment(
            pipeline=pipeline, segment_number=sd["segment_id"],
            start_kp=sd["kp_start"], end_kp=sd["kp_end"],
            length_km=sd["kp_end"] - sd["kp_start"],
            diameter_in=DIAMETER_IN, wall_thickness_in=WT_MM / 25.4,
            material_grade="API 5L X65", maop_psig=MAOP_PSIG,
            operating_pressure_psig=MAOP_PSIG,
            coating_type="FBE", coating_condition=sd["coating_condition"],
            cp_system="Rectifier-based", cp_condition=sd["cp_condition"],
            population_density=sd["population_density"], hca=sd["hca"],
        )
        s.add(seg)
        s.flush()
        segment_objs[sd["segment_id"]] = seg

        # -- defects belonging to this segment --
        seg_defects = [d for d in defect_records if segment_for_kp(d["kp"])["segment_id"] == sd["segment_id"]]
        inspection = Inspection(segment=seg, inspection_type="ILI", inspection_date=datetime(2026, 6, 1),
                                 provider="Synthetic Test Vendor", status="complete")
        s.add(inspection)
        s.flush()

        for d in seg_defects:
            defect = Defect(
                inspection=inspection, segment_id=seg.id,
                defect_type=d["type"], kp=d["kp"],
                depth_mm=d["depth"], length_mm=d["length"], width_mm=d["width"],
                predicted_failure_pressure_psig=d["pf"] * 145.038,
                pf_maop_ratio=d["ratio"], response_category=d["status"],
            )
            s.add(defect)
        s.flush()

        # -- engineering evidence for this segment --
        evidence = {"external_corrosion": None, "third_party_mechanical": None}
        for d in seg_defects:
            if d["type"] in CORROSION_TYPES:
                if evidence["external_corrosion"] is None or d["likelihood"] > evidence["external_corrosion"]:
                    evidence["external_corrosion"] = d["likelihood"]
            elif d["type"] in MECHANICAL_TYPES:
                if evidence["third_party_mechanical"] is None or d["likelihood"] > evidence["third_party_mechanical"]:
                    evidence["third_party_mechanical"] = d["likelihood"]

        # -- consequence --
        c_score, r_ft = calc_consequence_score(
            diameter_in=DIAMETER_IN, maop_psig=MAOP_PSIG,
            population_density=sd["population_density"], hca=sd["hca"]
        )
        cf = ConsequenceFactor(
            segment_id=seg.id, population_score=None, impact_radius_ft=r_ft,
            computed_consequence_score=c_score,
        )
        s.add(cf)

        # -- 9 threats, each with real RiskFactor rows --
        threat_definitions = build_segment_threats(sd, evidence)
        for t_def in threat_definitions:
            st = SegmentThreat(segment=seg, threat=threat_objs[t_def.name])
            s.add(st)
            s.flush()

            for factor in t_def.factors:
                rf = RiskFactor(
                    segment_threat=st, factor_name=factor.name,
                    data_type=DataType(factor.data_type), score=factor.score,
                    weight=factor.weight, evidence_note=factor.note,
                    source="Synthetic assessment run",
                )
                s.add(rf)

            result = assess_threat(t_def, c_score)
            st.likelihood_score = result.likelihood_score
            st.consequence_score = result.consequence_score
            st.risk_score = result.risk_index
            st.risk_level = result.risk_level
            st.last_calculated_at = datetime.utcnow()

    s.flush()

    # -----------------------------------------------------------------------
    # 5. Audit trail -- record that this run happened
    # -----------------------------------------------------------------------
    audit = AuditLog(
        table_name="segment_threats", record_id=0, field_changed="bulk_assessment",
        old_value=None, new_value="45 segment-threat risk assessments computed",
        changed_by="run_persist_to_database.py", reason="Initial 9-threat assessment run on MB-01",
    )
    s.add(audit)

    s.commit()

    section("WRITE COMPLETE")
    print(f"  Segments written:      {len(segment_objs)}")
    print(f"  Defects written:       {len(defect_records)}")
    print(f"  SegmentThreat rows:    {len(segment_objs) * 9}")


# =============================================================================
# VALIDATION: re-open the database fresh and query it back, to PROVE this is
# real persisted data, not just objects still sitting in memory.
# =============================================================================
section("VALIDATION -- RE-QUERYING FROM A FRESH CONNECTION")

engine2 = create_engine("sqlite:///pims.db")
with Session(engine2) as s2:
    from sqlalchemy import select, func

    n_segments = s2.scalar(select(func.count()).select_from(Segment))
    n_defects = s2.scalar(select(func.count()).select_from(Defect))
    n_segment_threats = s2.scalar(select(func.count()).select_from(SegmentThreat))
    n_risk_factors = s2.scalar(select(func.count()).select_from(RiskFactor))
    n_audit = s2.scalar(select(func.count()).select_from(AuditLog))

    print(f"  Segments in DB:        {n_segments}")
    print(f"  Defects in DB:         {n_defects}")
    print(f"  SegmentThreat rows:    {n_segment_threats}")
    print(f"  RiskFactor rows:       {n_risk_factors}")
    print(f"  AuditLog entries:      {n_audit}")

    print("\n  Top 5 highest-risk segment-threats (queried fresh from disk):")
    top = s2.execute(
        select(SegmentThreat, Segment.segment_number, ThreatModel.name)
        .join(Segment, SegmentThreat.segment_id == Segment.id)
        .join(ThreatModel, SegmentThreat.threat_id == ThreatModel.id)
        .order_by(SegmentThreat.risk_score.desc())
        .limit(5)
    ).all()
    for st, seg_num, threat_name in top:
        print(f"    {seg_num:<6}{threat_name:<35}risk={st.risk_score:<8}{st.risk_level}")

    print("\n  Full factor traceability for the #1 highest-risk item:")
    top_st = top[0][0]
    factors = s2.execute(
        select(RiskFactor).where(RiskFactor.segment_threat_id == top_st.id)
    ).scalars().all()
    for f in factors:
        print(f"    - {f.factor_name}: score={f.score}, weight={f.weight}, note='{f.evidence_note}'")

print("\n  This proves the data is REAL, persisted, and queryable -- not CSV files.")
