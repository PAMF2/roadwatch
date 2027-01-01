"""roadwatch: live freeway collision detector for California (research prototype). One command runs everything.

  python run.py                       collector + detector + scoreboard + page on http://localhost:8787
  python run.py --backfill DIR        first copy 5-minute files collected earlier (D<nn>_<stamp>.gz) from DIR
  python run.py --incidents FILE      first import an incident log collected earlier (JSONL)
  python run.py --archive DIR         read archive days from DIR instead of downloading them
  python run.py --once                one cycle (collect, detect, scoreboard), then stop; no page
  python run.py --port 8080           another port
  python run.py --model NAME          another model of model/ (manifest_NAME.json) instead of the default one
  python run.py --test-alert          send one test message to the channel set in config.json, then stop

Every 4 minutes: fetch the new sensor files, the incident feed and the message signs (incident texts and the
travel times some of them show), score the new 5-minute steps, write alarms, explain every alarm event, rebuild
the scoreboard, send alerts if they are configured (off by default). Every 30 minutes: the lane closures. Once a
day: the camera lists. The page reads what these steps wrote. Stop with Ctrl+C; start again at any time: nothing
is fetched, scored, written or alerted twice.
"""
import argparse
import datetime as dt
import os
import sys
import threading
import time
import traceback

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from roadwatch import (cameras, collect, context, detect, evaluate, explain, fuse, notify, profile,   # noqa: E402
                       server)
from roadwatch.common import Tail, day_of, fmt, log, now_pacific, path, write_json   # noqa: E402
from roadwatch.model import Model                                            # noqa: E402

CYCLE_S = 240


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--host", default="127.0.0.1", help="address the page listens on (default: this computer only)")
    ap.add_argument("--backfill", metavar="DIR")
    ap.add_argument("--incidents", metavar="FILE")
    ap.add_argument("--archive", metavar="DIR")
    ap.add_argument("--edges", action="store_true", help="also download the neighbouring archive days (see profile.py)")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--no-collect", action="store_true", help="do not fetch anything; work on the files on disk")
    ap.add_argument("--keep-days", type=int,
                    help="days of sensor files and scores kept (default: config.json \"retention\", 14; the arrays "
                         "and profiles the delay after a collision is computed from are kept 60 days)")
    ap.add_argument("--test-alert", action="store_true")
    ap.add_argument("--model", metavar="NAME",
                    help="use model/manifest_NAME.json instead of model/manifest.json (see the README)")
    ap.add_argument("--fixed-thresholds", action="store_true",
                    help="keep the model's fixed level thresholds even when the manifest turns the budget tracker on")
    a = ap.parse_args()
    if a.model:
        os.environ["ROADWATCH_MANIFEST"] = a.model
    if a.test_alert:
        notify.test_alert()
        return

    model = Model()                                   # stops here with a clear message if the bundle is damaged
    log(f"model {model.name}: {len(model.stations)} stations, tiers {[t['name'] for t in model.tiers]}")
    incidents = collect.Incidents()
    if a.backfill:
        log("backfill:", collect.backfill(a.backfill), "sensor files copied")
    if a.incidents:
        log("incidents imported:", incidents.import_file(a.incidents))
    if not a.once:
        srv = server.serve(a.port, a.host)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        log(f"page: http://localhost:{a.port}")
    det = detect.Detector(model, profile.Archive([a.archive]), download=not a.no_collect, edges=a.edges,
                          tracker=not a.fixed_thresholds)
    recurrence = explain.Recurrence(det.archive, det.S)
    alerts = notify.Notifier()
    if alerts.cfg["enabled"]:
        log(f"alerts: on, format {alerts.cfg['format']}, tiers {alerts.cfg['tiers']}")
    cams = cameras.Cameras()
    tiers = [t["name"] for t in model.tiers]
    recent_incidents = Tail(collect.incidents_path, "logged", hours=27)
    recent_alarms = Tail(detect.alarms_path, "alarm_time", hours=27)
    recent_lines = Tail(collect.details_path, "seen", hours=27)       # the coded lines of the dispatcher's log
    recent_closes = Tail(collect.closes_path, "gone", hours=27)       # the log entries that left the feed

    wait = CYCLE_S
    while True:
        t0 = time.time()
        status = {"started": fmt(now_pacific()), "error": None}
        try:
            if not a.no_collect:
                status["collect"] = collect.round_once(incidents, a.keep_days)
                n = cameras.refresh()                 # at most once a day
                if n is not None:
                    status["cameras"] = n
                n = context.fetch_closures()          # at most every 30 minutes
                if n is not None:
                    status["closures"] = n
                status["signs"], status["sign_times"] = context.fetch_signs()
            status["detect"] = det.update()
            sb = evaluate.update()
            status["scoreboard"] = sb["built"]
            ex = explain.update(det, recent_alarms.get(), recent_incidents.get(), cams, tiers, recurrence)
            if ex:
                status["explained"] = {"events": len(ex["events"]),
                                       "unexplained_strong": ex["summary"]["unexplained_strong"]}
            t = det.tracked(day_of(now_pacific()))
            status["thresholds"] = t["thresholds"] if t else "fixed"
            fused = fuse.update(det, recent_incidents.get(), recent_alarms.get(), cams, tiers,
                                signs=context.load_signs(fmt(now_pacific() - dt.timedelta(hours=27))),
                                flags=collect.flags_of(recent_lines.get()),
                                log_state=collect.log_state(recent_closes.get()),
                                sign_times=context.load_sign_times())
            if fused:
                status["fused"] = fused["summary"]["by_severity"]
                status["triage_rows"] = fused["stored"]
            status["alerts"] = alerts.cycle()
            now = now_pacific()
            if now.hour >= 20:                        # tomorrow's profile, before midnight needs it
                det.usual(day_of(now) + 1)
        except KeyboardInterrupt:
            raise
        except Exception as e:                        # a bad cycle must not stop the service
            status["error"] = f"{type(e).__name__}: {e}"
            traceback.print_exc()
        status["seconds"] = round(time.time() - t0, 1)
        write_json(path("status.json"), status)
        log("cycle", status)
        if a.once:
            break
        down = status["error"] or (status.get("collect", {}).get("errors") and not status["collect"]["sensor_files"])
        wait = min(wait * 2, 1800) if down else CYCLE_S          # back off while the feeds are down
        try:
            time.sleep(max(15, wait - (time.time() - t0)))
        except KeyboardInterrupt:
            break


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
