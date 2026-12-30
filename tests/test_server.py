"""The server answers its JSON endpoints and the page; the scoreboard never invents a number."""
import datetime as dt
import json
import os
import threading
import unittest
import urllib.error
import urllib.request

from helpers import TempData


def get(port, p):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{p}", timeout=20) as r:
        return r.status, r.headers.get("Content-Type", ""), r.read()


class Server(unittest.TestCase):
    def test_endpoints(self):
        from roadwatch import common, evaluate, server
        from roadwatch.collect import incident_row
        with TempData() as tmp:
            now = common.now_pacific()
            t = lambda m: common.fmt(now - dt.timedelta(minutes=m))
            base = {"district": 4, "score": 2.0, "speed_mph": 21.0, "usual_speed_mph": 62.0, "route": 80,
                    "direction": "E", "lat": 37.80, "lon": -122.30, "name": "test station"}
            common.append_jsonl(os.path.join(tmp, "alarms.jsonl"), [
                {**base, "station": 1, "time": t(25), "alarm_time": t(20), "level": "confirmed", "abs_pm": 10.0},
                {**base, "station": 2, "time": t(20), "alarm_time": t(15), "level": "day", "abs_pm": 10.8},
                {**base, "station": 3, "time": t(20), "alarm_time": t(15), "level": "day", "abs_pm": 40.0,
                 "lat": 38.2, "lon": -122.0, "speed_mph": None},
                {**base, "station": 9, "time": t(600), "alarm_time": t(595), "level": "day", "abs_pm": 10.0}])
            common.append_jsonl(os.path.join(tmp, "incidents.jsonl"), [
                incident_row("T1", "1182-Trfc Collision-No Inj", t(10), 37.805, -122.301, "I80 E / Test St", t(9)),
                incident_row("T2", "1125-Traffic Hazard", t(300), 36.0, -120.0, "Sr99 N", t(299))])
            evaluate.update()
            srv = server.serve(0)
            port = srv.server_address[1]
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                for p in ("/api/status", "/api/events", "/api/incidents", "/api/fused", "/api/scoreboard", "/api/model"):
                    code, ctype, body = get(port, p)
                    self.assertEqual(code, 200, p)
                    self.assertTrue(ctype.startswith("application/json"), p)
                    json.loads(body)
                ev = json.loads(get(port, "/api/events?minutes=60")[2])
                self.assertEqual(ev["tiers"][0], "confirmed")
                self.assertEqual(len(ev["events"]), 2, "two alarms of neighbouring stations are one event")
                e = [x for x in ev["events"] if x["level"] == "confirmed"][0]
                self.assertEqual(sorted(e["stations"]), [1, 2])
                self.assertEqual((e["match"], e["incident"]["id"], e["incident"]["minutes_after_event"]),
                                 ("collision", "T1", 10))
                self.assertIsNone([x for x in ev["events"] if x["level"] == "day"][0]["incident"])
                self.assertEqual(len(json.loads(get(port, "/api/events?minutes=1000")[2])["events"]), 3)
                inc = json.loads(get(port, "/api/incidents")[2])["incidents"]
                self.assertEqual([i["id"] for i in inc], ["T1"])
                sb = json.loads(get(port, "/api/scoreboard")[2])
                self.assertIn("sealed_test", sb)
                self.assertIn("not a detection by roadwatch", sb["fused"]["definition"])
                self.assertIsNone(sb["fused"]["summary"], "no fused event was built: no number may appear")
                self.assertEqual(json.loads(get(port, "/api/fused")[2])["events"], [])
                self.assertEqual([x["name"] for x in sb["tiers"]][-3:], ["month", "week", "day"])
                self.assertEqual(sb["tiers"][0]["name"], ev["tiers"][0])
                self.assertIsNone(sb["live"]["period"], "nothing was scored: no live number may appear")
                self.assertEqual(sb["live"]["tiers"], {})
                model = json.loads(get(port, "/api/model")[2])
                self.assertEqual(len(model["districts"]), 9)
                for p, kind in (("/", "text/html"), ("/app.js", "javascript"), ("/style.css", "text/css"),
                                ("/vendor/leaflet/leaflet.js", "javascript")):
                    code, ctype, body = get(port, p)
                    self.assertEqual(code, 200, p)
                    self.assertIn(kind, ctype)
                    self.assertGreater(len(body), 500)
                for p in ("/api/nothing", "/../run.py", "/..%2Frun.py"):
                    with self.assertRaises(urllib.error.HTTPError) as c:
                        get(port, p)
                    self.assertEqual(c.exception.code, 404)
            finally:
                srv.shutdown()
                srv.server_close()


class Scoreboard(unittest.TestCase):
    def test_small_numbers_are_not_shares(self):
        """One scored hour, one collision beside a scored station, one alarm on it: counts are given, the found
        share is 'not known yet', the precision is given with its count."""
        import numpy as np
        from roadwatch import common, evaluate
        from roadwatch.collect import incident_row
        from roadwatch.model import load_stations
        with TempData() as tmp:
            S = load_stations()
            j = int(np.nonzero((S.district.values == 4) & S.lat.notna().values)[0][0])
            s = S.iloc[j]
            day = common.day_of(dt.date(2026, 12, 30))
            score = np.full((common.DAY, len(S)), np.nan, np.float32)
            score[96:150, j] = 0.0                                     # 08:00 to 12:30
            os.makedirs(os.path.join(tmp, "state"))
            np.save(os.path.join(tmp, "state", "score_20261230.npy"), score)
            common.append_jsonl(os.path.join(tmp, "alarms.jsonl"), [
                {"station": int(s.id), "district": 4, "time": "2026-12-30 09:05", "alarm_time": "2026-12-30 09:10",
                 "level": "confirmed", "score": 2.0, "speed_mph": 20.0, "usual_speed_mph": 60.0, "route": int(s.fwy),
                 "direction": s["dir"], "abs_pm": float(s.abs_pm), "lat": float(s.lat), "lon": float(s.lon), "name": ""}])
            common.append_jsonl(os.path.join(tmp, "incidents.jsonl"), [
                incident_row("C1", "1183-Trfc Collision-Unkn Inj", "2026-12-30 09:00", float(s.lat) + 0.002, float(s.lon),
                             f"I{int(s.fwy)} {s['dir']} / Somewhere", "2026-12-30 07:00")])
            sb = evaluate.scoreboard()
            self.assertEqual(sb["incidents"]["collisions_in_range"], 1)
            c = sb["tiers"]["confirmed"]
            self.assertEqual((c["found"]["in_range"], c["found"]["found"]), (1, 1))
            self.assertEqual((c["found"]["known"], c["found"]["share"], c["found"]["text"]), (False, None, "not known yet"))
            self.assertEqual(c["delay"]["median"], 10.0)
            self.assertEqual((c["precision"]["events"], c["precision"]["with_collision"]), (1, 1))
            self.assertEqual((c["false_alarms"]["settled_alarms"], c["false_alarms"]["false"]), (1, 0))
            d = sb["tiers"]["day"]
            self.assertEqual(d["precision"]["events"], 0)
            self.assertIsNone(d["precision"]["share_collision"], "no event, no precision")


if __name__ == "__main__":
    unittest.main()
