"""
pims_live_server.py
----------------------
A tiny local web server (standard library only -- no new pip installs
needed) that:
  1. Serves the live dashboard HTML at http://localhost:8765
  2. Serves fresh JSON at http://localhost:8765/api/data, read directly
     from pims.db on every request -- so whenever you re-run
     run_persist_to_database.py with new data, refreshing the browser
     (or waiting for auto-refresh) shows the new numbers immediately.

Run:
    python pims_live_server.py

Then open:
    http://localhost:8765
"""

import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from models import Defect, Segment, ConsequenceFactor
from pims_engineering_to_risk_bridge import engineering_likelihood_score
from pims_risk_engine import score_to_level
from pims_action_engine import build_action_plan

DASHBOARD_PATH = Path(__file__).parent / "pims_live_dashboard.html"
DB_URL = "sqlite:///pims.db"
PORT = 8765


def fetch_live_data():
    """Opens a FRESH connection every call -- always reads current disk state."""
    engine = create_engine(DB_URL)
    with Session(engine) as s:
        rows = s.execute(
            select(Defect, Segment).join(Segment, Defect.segment_id == Segment.id)
        ).all()

        # cache consequence scores per segment (one query, not per-defect)
        cf_rows = s.execute(select(ConsequenceFactor)).scalars().all()
        cscore_by_segment = {cf.segment_id: cf.computed_consequence_score for cf in cf_rows}

        defect_results = []
        for i, (d, seg) in enumerate(rows, start=1):
            ratio = d.pf_maop_ratio or 0
            likelihood = engineering_likelihood_score(ratio)
            c_score = cscore_by_segment.get(seg.id, 50.0)
            risk_index = round((likelihood / 100) * (c_score / 100) * 100, 1)
            defect_results.append({
                "defect": f"D{i:03d}",
                "kp": round(d.kp, 2),
                "type": d.defect_type,
                "pf_maop_ratio": round(ratio, 2),
                "engineering_status": d.response_category,
                "risk_index": risk_index,
                "risk_level": score_to_level(risk_index),
            })

    return build_action_plan(defect_results)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            body = DASHBOARD_PATH.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)

        elif self.path == "/api/data":
            try:
                data = fetch_live_data()
                body = json.dumps(data).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(body)
            except Exception as e:
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": str(e)}).encode())

        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        pass  # keep the console quiet


if __name__ == "__main__":
    print(f"PIMS live server running at:  http://localhost:{PORT}")
    print("Open that address in your browser -- it refreshes automatically every 5 seconds.")
    print("Leave this window open. Press Ctrl+C to stop.")
    ThreadingHTTPServer(("localhost", PORT), Handler).serve_forever()