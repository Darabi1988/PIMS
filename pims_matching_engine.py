"""
pims_matching_engine.py
-------------------------
Two-stage engine:

  STAGE A -- Weld alignment: builds a linear correction (recorded_kp -> true
  reference frame) per run, using welds as fixed physical anchors. This is
  the step the original document's dataset was missing -- without it, raw
  KP comparison across runs drifts by meters over a 100 km line.

  STAGE B -- Defect matching: for each finding in a "new" run, searches a
  spatial window of candidates in the "old" run (after weld correction),
  scores each candidate on KP distance / clock / type / depth / length /
  width, and classifies as Strong Match / Review Required / No Match.
"""

import csv
import math
from collections import defaultdict


# ---------------------------------------------------------------------------
# STAGE A: Weld alignment
# ---------------------------------------------------------------------------

def load_welds(path):
    welds_by_run = defaultdict(dict)  # run -> {weld_seq: recorded_kp}
    with open(path) as f:
        for row in csv.DictReader(f):
            welds_by_run[int(row["run"])][int(row["weld_seq"])] = float(row["recorded_kp"])
    return welds_by_run


def fit_linear_correction(welds_by_run, from_run, to_run):
    """
    Fits recorded_kp(to_run) = a + b * recorded_kp(from_run) using shared
    welds (matched by sequence number -- welds don't move or get added
    between runs, so sequence-based matching is safe here).
    Returns (a, b) such that: corrected_kp = a + b * raw_kp
    """
    xs, ys = [], []
    for seq, kp_from in welds_by_run[from_run].items():
        kp_to = welds_by_run[to_run].get(seq)
        if kp_to is not None:
            xs.append(kp_from)
            ys.append(kp_to)

    n = len(xs)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    den = sum((x - mean_x) ** 2 for x in xs)
    b = num / den if den else 1.0
    a = mean_y - b * mean_x
    return a, b


def correct_kp(raw_kp, correction):
    a, b = correction
    return a + b * raw_kp


# ---------------------------------------------------------------------------
# STAGE B: Defect matching
# ---------------------------------------------------------------------------

def load_findings(path):
    by_run = defaultdict(list)
    with open(path) as f:
        for row in csv.DictReader(f):
            row["run"] = int(row["run"])
            row["kp"] = float(row["kp"])
            row["orientation_deg"] = float(row["orientation_deg"])
            row["depth_mm"] = float(row["depth_mm"])
            row["length_mm"] = float(row["length_mm"])
            row["width_mm"] = float(row["width_mm"])
            by_run[row["run"]].append(row)
    return by_run


def clock_diff(a, b):
    """Circular angular difference, 0-180 degrees."""
    d = abs(a - b) % 360
    return min(d, 360 - d)


def match_score(old_f, new_f, old_kp_corrected):
    """Returns a 0-100 confidence score that old_f and new_f are the same defect."""
    kp_dist_m = abs(new_f["kp"] - old_kp_corrected) * 1000
    kp_score = max(0, 1 - kp_dist_m / 30)  # 30 m window -> 0 score at edge

    ang_diff = clock_diff(old_f["orientation_deg"], new_f["orientation_deg"])
    clock_score = max(0, 1 - ang_diff / 45)

    type_score = 1.0 if old_f["type"] == new_f["type"] else 0.0

    depth_diff = abs(new_f["depth_mm"] - old_f["depth_mm"])
    depth_score = max(0, 1 - depth_diff / 8)  # tolerant of growth

    length_diff = abs(new_f["length_mm"] - old_f["length_mm"])
    length_score = max(0, 1 - length_diff / 60)

    weighted = (
        0.35 * kp_score +
        0.25 * clock_score +
        0.15 * type_score +
        0.15 * depth_score +
        0.10 * length_score
    )
    return round(weighted * 100, 1)


def classify(score):
    if score >= 90:
        return "Strong Match"
    elif score >= 50:
        return "Review Required"
    else:
        return "No Match"


def match_runs(old_findings, new_findings, correction, search_window_km=0.05):
    """
    For each finding in new_findings, find the best candidate in
    old_findings (within a spatial window, after weld correction) and
    score it. Returns a list of match records.
    """
    results = []
    old_with_corrected_kp = [
        (f, correct_kp(f["kp"], correction)) for f in old_findings
    ]

    for new_f in new_findings:
        candidates = [
            (old_f, old_kp_c, match_score(old_f, new_f, old_kp_c))
            for old_f, old_kp_c in old_with_corrected_kp
            if abs(old_kp_c - new_f["kp"]) <= search_window_km
        ]
        candidates.sort(key=lambda c: c[2], reverse=True)

        if candidates:
            best_old, _, best_score = candidates[0]
            results.append({
                "new_finding": new_f["finding_id"],
                "matched_old_finding": best_old["finding_id"],
                "score": best_score,
                "status": classify(best_score),
                "n_candidates": len(candidates),
                "runner_up_score": candidates[1][2] if len(candidates) > 1 else None,
            })
        else:
            results.append({
                "new_finding": new_f["finding_id"],
                "matched_old_finding": None,
                "score": 0.0,
                "status": "New / No Prior Finding",
                "n_candidates": 0,
                "runner_up_score": None,
            })
    return results
