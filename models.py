"""
models.py
----------
PIMS v1 data model (Phase 1 -- Data Model, per the proposed architecture),
with three fixes applied on top of the original draft:

  FIX 1: Evidence is stored factor-level (risk_factors table), not as one
         aggregate likelihood number + free-text note. Every score is
         traceable to a named, weighted input -- and doubles as future ML
         training data (feature, weight, label).

  FIX 2: ConsequenceFactor + a real potential-impact-radius calculation
         (ASME B31.8S Section 3.2: r = 0.69 * d * sqrt(p)) replace pure
         subjective scoring.

  FIX 3: PerformanceMetric and ManagementOfChangeEvent tables added, so the
         product can demonstrate Section 9 and Section 11 compliance to a
         client -- not just Section 5-8.
"""

import enum
import math
from datetime import datetime

from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text, Enum
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


# ---------------------------------------------------------------------------
# Core hierarchy: Organization -> Pipeline -> Segment
# ---------------------------------------------------------------------------

class Organization(Base):
    __tablename__ = "organizations"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    country = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

    pipelines = relationship("Pipeline", back_populates="organization")


class Pipeline(Base):
    __tablename__ = "pipelines"
    id = Column(Integer, primary_key=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False)
    name = Column(String, nullable=False)
    pipeline_number = Column(String)
    service = Column(String)              # e.g. "Natural Gas"
    diameter_in = Column(Float)
    material_grade = Column(String)       # e.g. "API 5L X65"
    smys_psi = Column(Float)              # Specified Minimum Yield Strength
    wall_thickness_in = Column(Float)
    maop_psig = Column(Float)
    construction_year = Column(Integer)
    status = Column(String, default="active")
    created_at = Column(DateTime, default=datetime.utcnow)

    organization = relationship("Organization", back_populates="pipelines")
    segments = relationship("Segment", back_populates="pipeline")


class Segment(Base):
    __tablename__ = "segments"
    id = Column(Integer, primary_key=True)
    pipeline_id = Column(Integer, ForeignKey("pipelines.id"), nullable=False)
    segment_number = Column(String, nullable=False)

    start_kp = Column(Float)
    end_kp = Column(Float)
    length_km = Column(Float)

    diameter_in = Column(Float)
    wall_thickness_in = Column(Float)
    material_grade = Column(String)
    maop_psig = Column(Float)
    operating_pressure_psig = Column(Float)

    coating_type = Column(String)
    coating_condition = Column(String)   # Good / Fair / Poor
    cp_system = Column(String)
    cp_condition = Column(String)        # Good / Marginal / Poor

    population_density = Column(String)  # none/rural/suburban/urban/high_density
    hca = Column(Boolean, default=False) # High Consequence Area flag

    latitude_start = Column(Float)
    longitude_start = Column(Float)
    latitude_end = Column(Float)
    longitude_end = Column(Float)

    created_at = Column(DateTime, default=datetime.utcnow)

    pipeline = relationship("Pipeline", back_populates="segments")
    segment_threats = relationship("SegmentThreat", back_populates="segment")
    inspections = relationship("Inspection", back_populates="segment")
    performance_metrics = relationship("PerformanceMetric", back_populates="segment")
    moc_events = relationship("ManagementOfChangeEvent", back_populates="segment")

    def pct_smys(self) -> float:
        """Operating stress as % SMYS -- hoop stress = P*D/(2t)."""
        if not (self.operating_pressure_psig and self.diameter_in and self.wall_thickness_in):
            return None
        hoop = self.operating_pressure_psig * self.diameter_in / (2 * self.wall_thickness_in)
        smys = getattr(self.pipeline, "smys_psi", None) if self.pipeline else None
        return round(hoop / smys * 100, 1) if smys else None

    def potential_impact_radius_ft(self) -> float:
        """ASME B31.8S Section 3.2: r = 0.69 * d * sqrt(p)"""
        if not (self.diameter_in and self.maop_psig):
            return None
        return round(0.69 * self.diameter_in * math.sqrt(self.maop_psig), 1)


# ---------------------------------------------------------------------------
# Threats (the 9 categories / 21 causes from Section 2.2)
# ---------------------------------------------------------------------------

class ThreatGroup(str, enum.Enum):
    TIME_DEPENDENT = "time-dependent"
    RESIDENT = "resident"
    RANDOM = "random"


class Threat(Base):
    """Master list -- the 9 (or 21, if you want cause-level granularity) threats."""
    __tablename__ = "threats"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False, unique=True)
    group = Column(Enum(ThreatGroup), nullable=False)
    description = Column(Text)


class SegmentThreat(Base):
    """Links a segment to a threat, with the COMPUTED (not manually entered) scores."""
    __tablename__ = "segment_threats"
    id = Column(Integer, primary_key=True)
    segment_id = Column(Integer, ForeignKey("segments.id"), nullable=False)
    threat_id = Column(Integer, ForeignKey("threats.id"), nullable=False)

    active = Column(Boolean, default=True)
    exclusion_justification = Column(Text)  # required if active=False, per Section 5 exclusion criteria

    # These are DERIVED fields, computed from RiskFactor rows below -- never entered by hand.
    likelihood_score = Column(Float)   # 0-100, computed
    consequence_score = Column(Float)  # 0-100, computed
    risk_score = Column(Float)         # computed
    risk_level = Column(String)        # Low/Medium/High/Critical, computed

    last_calculated_at = Column(DateTime)

    segment = relationship("Segment", back_populates="segment_threats")
    threat = relationship("Threat")
    risk_factors = relationship("RiskFactor", back_populates="segment_threat")


# ---------------------------------------------------------------------------
# FIX 1: factor-level evidence, not a single number + free text
# ---------------------------------------------------------------------------

class DataType(str, enum.Enum):
    MATERIAL = "material"
    PIPE = "pipe"
    DEFECT = "defect"


class RiskFactor(Base):
    """
    One weighted, named, auditable input into a SegmentThreat's likelihood score.
    This is the table that makes risk scores explainable AND becomes ML training
    data later (feature_name, score, weight, label=eventual_outcome).
    """
    __tablename__ = "risk_factors"
    id = Column(Integer, primary_key=True)
    segment_threat_id = Column(Integer, ForeignKey("segment_threats.id"), nullable=False)

    factor_name = Column(String, nullable=False)      # e.g. "Coating condition"
    data_type = Column(Enum(DataType), nullable=False)
    score = Column(Float, nullable=False)              # 0-100, 0=best condition, 100=worst
    weight = Column(Float, nullable=False)              # fraction of this threat's likelihood (sum to 1.0)
    evidence_note = Column(Text)                        # justification, kept for audit (Section 5.5)
    source = Column(String)                             # e.g. "2024 CIS survey", "ILI run 2023-04"
    recorded_at = Column(DateTime, default=datetime.utcnow)
    recorded_by = Column(String)

    segment_threat = relationship("SegmentThreat", back_populates="risk_factors")


# ---------------------------------------------------------------------------
# FIX 2: consequence factors with the real impact-radius formula
# ---------------------------------------------------------------------------

class ConsequenceFactor(Base):
    """
    Segment-level (not threat-level) consequence inputs -- consequence mostly
    doesn't vary by threat, only by geometry/pressure/population, per Section 3.
    """
    __tablename__ = "consequence_factors"
    id = Column(Integer, primary_key=True)
    segment_id = Column(Integer, ForeignKey("segments.id"), nullable=False)

    population_score = Column(Float)        # 0-100
    environmental_sensitivity_score = Column(Float)
    product_hazard_score = Column(Float)
    economic_impact_score = Column(Float)

    # Computed, not entered -- from Segment.potential_impact_radius_ft()
    impact_radius_ft = Column(Float)

    computed_consequence_score = Column(Float)  # blended 0-100 result
    calculated_at = Column(DateTime, default=datetime.utcnow)


def compute_consequence(segment: Segment, cf: ConsequenceFactor) -> float:
    """Blends the real Section 3.2 impact radius with exposure factors."""
    r = segment.potential_impact_radius_ft() or 0
    radius_component = min(100, max(0, (r - 50) / (600 - 50) * 100))
    blended = (
        0.30 * radius_component +
        0.30 * (cf.population_score or 0) +
        0.20 * (cf.environmental_sensitivity_score or 0) +
        0.20 * (cf.product_hazard_score or 0)
    )
    return round(min(100, blended), 1)


# ---------------------------------------------------------------------------
# Inspections & defects (unchanged from the original proposal, kept for completeness)
# ---------------------------------------------------------------------------

class Inspection(Base):
    __tablename__ = "inspections"
    id = Column(Integer, primary_key=True)
    segment_id = Column(Integer, ForeignKey("segments.id"), nullable=False)
    inspection_type = Column(String)   # ILI / Direct Assessment / Hydrotest / ECDA / CP Survey
    inspection_date = Column(DateTime)
    provider = Column(String)
    tool = Column(String)
    status = Column(String)
    report_reference = Column(String)

    segment = relationship("Segment", back_populates="inspections")
    defects = relationship("Defect", back_populates="inspection")


class Defect(Base):
    __tablename__ = "defects"
    id = Column(Integer, primary_key=True)
    inspection_id = Column(Integer, ForeignKey("inspections.id"), nullable=False)
    segment_id = Column(Integer, ForeignKey("segments.id"), nullable=False)

    defect_type = Column(String)
    kp = Column(Float)
    depth_mm = Column(Float)
    length_mm = Column(Float)
    width_mm = Column(Float)
    measurement_uncertainty = Column(Float)

    predicted_failure_pressure_psig = Column(Float)  # Pf, per Section 7 logic
    pf_maop_ratio = Column(Float)                     # computed
    response_category = Column(String)                # Immediate/Scheduled/Monitored, computed

    status = Column(String, default="open")

    inspection = relationship("Inspection", back_populates="defects")


# ---------------------------------------------------------------------------
# FIX 3: Section 9 (Performance) and Section 11 (Management of Change)
# ---------------------------------------------------------------------------

class PerformanceMetric(Base):
    """
    Section 9 compliance data -- lets the product PROVE the program is
    being measured, not just that risk scores exist.
    """
    __tablename__ = "performance_metrics"
    id = Column(Integer, primary_key=True)
    segment_id = Column(Integer, ForeignKey("segments.id"))
    pipeline_id = Column(Integer, ForeignKey("pipelines.id"))

    metric_type = Column(String)   # e.g. "repairs_on_schedule_pct", "third_party_near_miss_count"
    period_start = Column(DateTime)
    period_end = Column(DateTime)
    value = Column(Float)
    target_value = Column(Float)
    notes = Column(Text)

    segment = relationship("Segment", back_populates="performance_metrics")


class ManagementOfChangeEvent(Base):
    """
    Section 11 compliance data -- every one of these is a documented
    trigger from the standard's own list (pressure increase, land-use
    change, gas composition change, flow direction change, etc.)
    """
    __tablename__ = "management_of_change_events"
    id = Column(Integer, primary_key=True)
    segment_id = Column(Integer, ForeignKey("segments.id"), nullable=False)

    change_type = Column(String)   # e.g. "population_increase", "pressure_increase", "gas_composition_change"
    description = Column(Text)
    identified_date = Column(DateTime, default=datetime.utcnow)
    risk_reassessment_triggered = Column(Boolean, default=True)
    reassessment_completed_date = Column(DateTime)
    approved_by = Column(String)
    status = Column(String, default="open")

    segment = relationship("Segment", back_populates="moc_events")


# ---------------------------------------------------------------------------
# Actions / plan / audit (unchanged, kept for completeness)
# ---------------------------------------------------------------------------

class IntegrityAction(Base):
    __tablename__ = "integrity_actions"
    id = Column(Integer, primary_key=True)
    segment_id = Column(Integer, ForeignKey("segments.id"), nullable=False)
    threat_id = Column(Integer, ForeignKey("threats.id"))
    segment_threat_id = Column(Integer, ForeignKey("segment_threats.id"))

    action_type = Column(String)   # ILI / Direct Assessment / Repair / Monitor / Patrol increase
    priority = Column(String)      # Immediate / Scheduled / Monitored
    due_date = Column(DateTime)
    status = Column(String, default="open")
    responsible_person = Column(String)
    notes = Column(Text)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id = Column(Integer, primary_key=True)
    table_name = Column(String)
    record_id = Column(Integer)
    field_changed = Column(String)
    old_value = Column(String)
    new_value = Column(String)
    changed_by = Column(String)
    changed_at = Column(DateTime, default=datetime.utcnow)
    reason = Column(Text)
