"""
pims_data_quality.py
-----------------------
Validates raw ILI findings BEFORE they enter the matching pipeline.
This is exactly the check the earlier document described: catching
physically-impossible or malformed rows instead of silently accepting
them.

A row is REJECTED (not used) if it fails a hard physical constraint.
A row is FLAGGED (used, but marked for review) if it's suspicious but
not impossible.
"""

WALL_THICKNESS_MM = 9.5
PIPELINE_LENGTH_KM = 100.0
VALID_TYPES = {"Metal Loss", "Dent", "Gouge", "Crack-like"}


def validate_finding(row: dict, wall_thickness_mm: float = WALL_THICKNESS_MM):
    """
    Returns (is_valid, issues) where issues is a list of (severity, message)
    tuples. severity is 'REJECT' (row is unusable) or 'FLAG' (usable, but
    needs review).
    """
    issues = []

    try:
        depth = float(row["depth_mm"])
        length = float(row["length_mm"])
        width = float(row["width_mm"])
        kp = float(row["kp"])
        orientation = float(row["orientation_deg"])
    except (ValueError, KeyError) as e:
        return False, [("REJECT", f"Missing or non-numeric field: {e}")]

    # --- Hard physical constraints (REJECT) ---
    if depth <= 0:
        issues.append(("REJECT", f"Depth {depth}mm is not positive"))
    if depth > wall_thickness_mm:
        issues.append(("REJECT", f"Depth {depth}mm exceeds wall thickness {wall_thickness_mm}mm -- physically impossible"))
    if length <= 0 or width <= 0:
        issues.append(("REJECT", f"Length/width must be positive (got L={length}, W={width})"))
    if not (0 <= kp <= PIPELINE_LENGTH_KM):
        issues.append(("REJECT", f"KP {kp} outside pipeline range [0, {PIPELINE_LENGTH_KM}]"))
    if not (0 <= orientation < 360):
        issues.append(("REJECT", f"Orientation {orientation} degrees outside valid range [0, 360)"))
    if row.get("type") not in VALID_TYPES:
        issues.append(("REJECT", f"Unknown defect type '{row.get('type')}'"))

    # --- Suspicious but not impossible (FLAG) ---
    if depth > 0.85 * wall_thickness_mm:
        issues.append(("FLAG", f"Depth {depth}mm is >85% of wall thickness -- verify measurement, near-critical"))
    if length > 500:
        issues.append(("FLAG", f"Length {length}mm is unusually long -- verify"))

    is_valid = not any(sev == "REJECT" for sev, _ in issues)
    return is_valid, issues


def validate_dataset(rows: list[dict], wall_thickness_mm: float = WALL_THICKNESS_MM):
    """
    Returns (clean_rows, rejected_rows_with_reasons, flagged_rows_with_reasons)
    """
    clean, rejected, flagged = [], [], []
    for row in rows:
        is_valid, issues = validate_finding(row, wall_thickness_mm)
        if not is_valid:
            rejected.append((row, [msg for sev, msg in issues if sev == "REJECT"]))
        else:
            clean.append(row)
            flags = [msg for sev, msg in issues if sev == "FLAG"]
            if flags:
                flagged.append((row, flags))
    return clean, rejected, flagged
