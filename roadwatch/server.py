"""The web server: the live page and its JSON endpoints, standard library only.

  /                         the page (web/index.html, app.js, style.css, vendor/)
  /api/status               clock, newest scored step per district, the last cycle's report; in it
                            `cycle.detect.measuring`: per district, the stations that measure at its newest
                            step (`measuring` of `stations`, `share`), and `outage`: none on the three latest
                            steps that have a file
  /api/events?minutes=60    alarm events of the last N minutes with their nearest incident and nearby cameras
  /api/incidents?minutes=60 highway patrol incidents logged in the last N minutes
  /api/fused?minutes=60     logged freeway collisions of the last N minutes with their measured traffic impact,
                            sorted by the delay the sensors measure now (`delay_now_vh`: vehicle-hours lost in the
                            newest 5-minute step, times 12 for a rate per hour; `rank`, `stations_used`, `age_min`);
                            collisions without a number (`delay_status` says why) come after the ranked ones.
                            `rank` counts over every collision ranked in the state (3 hours after the log): ask
                            for minutes=180 or more to get all of them, 1, 2, 3 ... without a gap.
                            Per collision also `log` (is the log entry still in the feed, when last seen, its
                            type now), `road_state` (still slow / flowing again / no queue, from the loops),
                            `sign` (a Caltrans message sign matched by the strict rule of fuse.match_signs),
                            `flags` and `blocking_5min` (codes of the dispatcher's lines), `sign_time` (the
                            minutes a sign before the collision shows to a place past it; `lowest`, the
                            lowest it showed in 14 days, over `lowest_days` days seen; `change_since_log`;
                            `end_by`, how the end of the sign's stretch was placed; `shown`, whether the
                            page shows it; for 3 hours, with or without loops; not tested, so it moves no
                            rank and no class); `notes` says what is known about each and how little
  /api/scoreboard           the live scoreboard beside the sealed-test numbers of the model manifest; under
                            `explained.unexplained_strong` the two follow-up counts of the alarms with nothing
                            logged nearby (`incident_logged_later`: wide rule; `followed_nearby`: its 3 km part
                            alone; `followed_at_place`: 800 m, same route and direction, 60 minutes) and `chance`
                            (what the last two give without an alarm);
                            `follow_note`: what was measured about such alarms on the 2024 archive
  /api/model                the model manifest (tiers, training period) and the district boxes

It only reads files that the collector, detector and scoreboard write in `data/`; it never writes.

  python -m roadwatch.server --port 8787
"""
import argparse
import datetime as dt
import json
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import numpy as np

from . import detect, evaluate, explain, fuse
from .cameras import Cameras
from .collect import incidents_path
from .common import DISTRICT_NAMES, DISTRICTS, WEB, Tail, fmt, manifest_file, now_pacific, path, read_json
from .model import load_stations

MAX_MINUTES = 24 * 60
EXPLAINED = ("head", "tail", "queue_km", "queue_stations", "cause", "sign", "works", "recurring", "class",
             "class_at_alarm", "collision_near", "collision_any_rule", "strong", "unexplained_strong", "follow")


class App:
    """Builds the JSON answers. One instance per server."""

    def __init__(self):
        self.manifest = read_json(manifest_file())
        self.tiers = [t["name"] for t in self.manifest["tiers"]]
        self.alarms = Tail(detect.alarms_path, "alarm_time")
        self.incidents = Tail(incidents_path, "logged")
        self.cameras = Cameras()
        self._ex = (None, None, {})
        S = load_stations()
        self.boxes = {}
        for d in DISTRICTS:
            s = S[(S.district == d) & S.lat.notna()]
            self.boxes[str(d)] = {"name": DISTRICT_NAMES[d], "stations": int((S.district == d).sum()),
                                  "box": [[float(s.lat.min()), float(s.lon.min())],
                                          [float(s.lat.max()), float(s.lon.max())]]}

    def _explained(self):
        """(summary, {event id: event}) of data/events.json, read again only when the file changed."""
        p = explain.events_path()
        m = os.path.getmtime(p) if os.path.exists(p) else None
        if m != self._ex[0]:
            x = read_json(p, None) or {}
            self._ex = (m, x.get("summary"), {e["id"]: e for e in x.get("events", [])})
        return self._ex[1], self._ex[2]

    def _incidents(self):
        rows = self.incidents.get()
        for r in rows:
            if "_t" not in r:
                r["_t"] = evaluate.minutes(r["logged"])
        return rows

    def status(self):
        st = read_json(path("status.json"), {})
        return {"now": fmt(now_pacific()), "model": self.manifest["name"], "cycle": st,
                "cameras": len(self.cameras.load()), **detect.status()}

    def events(self, minutes=60):
        now = now_pacific()
        since = fmt(now - dt.timedelta(minutes=minutes))
        ev = evaluate.current_events(self.alarms.get(), self._incidents(), self.tiers, since, self.cameras)
        # the explanation of each event (head, cause, class, follow-up) comes from the last cycle of explain.py
        known = self._explained()[1]
        for e in ev:
            x = known.get(e["id"])
            if x:
                e.update({k: x.get(k) for k in EXPLAINED})
        counts = {t: sum(e["level"] == t for e in ev) for t in self.tiers}
        return {"now": fmt(now), "minutes": minutes, "tiers": self.tiers, "counts": counts,
                "classes": list(explain.CLASSES), "events": ev}

    def incident_list(self, minutes=60):
        now = now_pacific()
        since = fmt(now - dt.timedelta(minutes=minutes))
        rows = [{k: r.get(k) for k in ("id", "type", "collision", "logged", "lat", "lon", "place", "route",
                                       "direction")} for r in self._incidents() if r["logged"] >= since]
        return {"now": fmt(now), "minutes": minutes, "incidents": rows}

    def fused(self, minutes=60):
        f = read_json(fuse.fused_path(), None) or {"events": [], "built": None, "definition": fuse.DEFINITION}
        now = now_pacific()
        since = fmt(now - dt.timedelta(minutes=minutes))
        # the order of the file (fuse.build). A collision is ranked for 3 hours of sensor data, and the sensor
        # data runs some minutes behind the clock: a request for 3 hours or more gets every ranked one
        whole = minutes >= fuse.RANKED_MINUTES
        events = [e for e in f["events"] if e["time"] >= since or (whole and e.get("rank"))]
        for e in events:
            e["age_min"] = int((now - dt.datetime.strptime(e["time"], "%Y-%m-%d %H:%M")).total_seconds() // 60)
        return {"now": fmt(now), "minutes": minutes, "built": f["built"], "definition": f["definition"],
                "ranking_note": fuse.RANKING_NOTE, "ranking_source": fuse.RANKING_SOURCE, "notes": fuse.NOTES,
                "ranked_minutes": fuse.RANKED_MINUTES, "severities": list(fuse.SEVERITIES), "events": events}

    def scoreboard(self):
        m = self.manifest
        f = read_json(fuse.fused_path(), None) or {}
        st = read_json(path("status.json"), {})
        return {"live": read_json(path("scoreboard.json"), None), "model": m["name"],
                "explained": self._explained()[0], "follow_note": explain.FOLLOW_NOTE,
                "follow_source": explain.FOLLOW_SOURCE, "thresholds": st.get("thresholds"),
                "budget_share": m.get("budget_share"),
                "fused": {"definition": fuse.DEFINITION, "summary": f.get("summary"), "thresholds": f.get("thresholds")},
                "sealed_test": m.get("sealed_test"), "validation": m.get("validation"),
                "earlier_model": m.get("earlier_model"), "training": m.get("training"),
                "tiers": [{k: t.get(k) for k in ("name", "label", "note", "allowed_false_alarms_per_station_day",
                                                 "min_score", "persist", "confirm", "target_precision",
                                                 "validation", "test")} for t in m["tiers"]]}

    def model(self):
        m = {k: v for k, v in self.manifest.items()}
        return {"manifest": m, "districts": self.boxes}


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        server_version = "roadwatch"

        def log_message(self, *a):                       # quiet: one line per request is noise here
            pass

        def _send(self, code, body, ctype):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "max-age=86400" if "/vendor/" in self.path else "no-store")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, obj, code=200):
            body = json.dumps(_no_nan(obj), default=_plain, allow_nan=False).encode("utf-8")
            self._send(code, body, "application/json; charset=utf-8")

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            try:
                minutes = max(1, min(MAX_MINUTES, int(q.get("minutes", ["60"])[0])))
            except ValueError:
                minutes = 60
            try:
                if u.path == "/api/status":
                    return self._json(app.status())
                if u.path == "/api/events":
                    return self._json(app.events(minutes))
                if u.path == "/api/incidents":
                    return self._json(app.incident_list(minutes))
                if u.path == "/api/fused":
                    return self._json(app.fused(minutes))
                if u.path == "/api/scoreboard":
                    return self._json(app.scoreboard())
                if u.path == "/api/model":
                    return self._json(app.model())
                if u.path.startswith("/api/"):
                    return self._json({"error": "no such endpoint"}, 404)
                return self._static(u.path)
            except (BrokenPipeError, ConnectionError):
                pass
            except Exception as e:                       # the page keeps working when one answer fails
                try:
                    self._json({"error": f"{type(e).__name__}: {e}"}, 500)
                except OSError:
                    pass

        def _static(self, p):
            rel = "index.html" if p in ("", "/") else p.lstrip("/")
            full = os.path.realpath(os.path.join(WEB, rel))
            if not full.startswith(os.path.realpath(WEB) + os.sep) or not os.path.isfile(full):
                return self._send(404, b"not found", "text/plain; charset=utf-8")
            ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype in ("application/javascript", "text/javascript"):
                ctype += "; charset=utf-8"
            with open(full, "rb") as f:
                self._send(200, f.read(), ctype)

    return Handler


def _plain(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return str(o)


def _no_nan(o):
    """NaN is not JSON: replace by None (deep); keys that start with "_" are working values and are dropped."""
    if isinstance(o, float):
        return o if o == o and abs(o) != float("inf") else None
    if isinstance(o, dict):
        return {k: _no_nan(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, (list, tuple)):
        return [_no_nan(v) for v in o]
    return o


def serve(port=8787, host="127.0.0.1"):
    """Start the server; returns it (call .serve_forever(), or run it in a thread)."""
    mimetypes.add_type("application/javascript", ".js")
    return ThreadingHTTPServer((host, port), make_handler(App()))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--host", default="127.0.0.1")
    a = ap.parse_args()
    srv = serve(a.port, a.host)
    print(f"roadwatch page: http://localhost:{a.port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
