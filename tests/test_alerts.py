"""Cameras near an event, and alerts: sent once per confirmed event, marked as unverified, rate limited."""
import datetime as dt
import json
import os
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from helpers import FIXTURES, TempData


class Cameras(unittest.TestCase):
    def test_list_and_choice(self):
        from roadwatch import cameras, common
        with open(os.path.join(FIXTURES, "cctv_sample.json"), encoding="utf-8") as f:
            rows = cameras.parse_list(f.read())
        self.assertEqual(len(rows), 4, "the camera that is out of service is left out")
        self.assertEqual({r["route"] for r in rows}, {80})
        self.assertTrue(all(r["url"].startswith("https://cwwp2.dot.ca.gov/") for r in rows))
        with TempData():
            common.write_json(cameras.cameras_path(), {"fetched": time.time(), "districts": {"4": rows}})
            cams = cameras.Cameras()
            # at the Bryant Street camera (looks East), 150 m from the Fremont camera (looks West)
            got = cams.near(80, "E", 37.78428, -122.39346)
            self.assertEqual(len(got), 3)
            self.assertEqual((got[0]["direction"], got[0]["km"]), ("E", 0.0))
            got = cams.near(80, "W", 37.78428, -122.39346)
            self.assertEqual([c["direction"] for c in got[:2]], ["W", "E"],
                             "westbound traffic: the camera looking West comes first although it is 150 m further")
            self.assertLess(got[1]["km"], got[0]["km"])
            self.assertEqual(set(got[0]), {"name", "url", "km", "direction", "update_min"})
            self.assertEqual(cams.near(80, "E", 37.90, -122.30), [], "nothing within 2 km")
            self.assertEqual(cams.near(101, "N", 37.78428, -122.39346), [], "another route")
            ev = cams.attach([{"route": 80, "direction": "E", "lat": 37.77, "lon": -122.405},
                              {"route": 5, "direction": "N", "lat": 34.0, "lon": -118.2}])
            self.assertTrue(ev[0]["cameras"])
            self.assertEqual(ev[1]["cameras"], [])
        with TempData():
            self.assertIsNone(cameras.Cameras().attach([{"route": 80, "direction": "E", "lat": 37.77, "lon": -122.4}])[0]
                              ["cameras"], "no list fetched yet: unknown, not 'no camera'")


class Sink:
    """A local web server that keeps what is posted to it."""

    def __enter__(self):
        got = self.got = []

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                got.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(204)
                self.end_headers()

            def log_message(self, *a):
                pass
        self.srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}/hook"
        return self

    def __exit__(self, *exc):
        self.srv.shutdown()
        self.srv.server_close()


def alarm(station, minutes_ago, level, pm, now):
    t = (now - dt.timedelta(minutes=minutes_ago)).strftime("%Y-%m-%d %H:%M")
    return {"station": station, "district": 4, "time": t, "alarm_time": t, "level": level, "score": 4.0,
            "speed_mph": 18.0, "usual_speed_mph": 61.0, "route": 80, "direction": "E", "abs_pm": pm, "lat": 37.8,
            "lon": -122.3, "name": f"station {station}"}


class Alerts(unittest.TestCase):
    def setUp(self):
        self.old = os.environ.get("ROADWATCH_CONFIG")

    def tearDown(self):
        os.environ.pop("ROADWATCH_CONFIG", None)
        if self.old:
            os.environ["ROADWATCH_CONFIG"] = self.old

    def configure(self, tmp, **alerts):
        from roadwatch import common
        os.environ["ROADWATCH_CONFIG"] = os.path.join(tmp, "config.json")
        common.write_json(os.environ["ROADWATCH_CONFIG"], {"alerts": alerts})

    def test_once_per_event(self):
        from roadwatch import common, notify
        with TempData() as tmp, Sink() as sink:
            now = common.now_pacific()
            alarms = os.path.join(tmp, "alarms.jsonl")
            common.append_jsonl(alarms, [alarm(1, 10, "confirmed", 10.0, now), alarm(2, 8, "confirmed", 10.5, now),
                                         alarm(3, 10, "day", 50.0, now), alarm(4, 50, "confirmed", 90.0, now)])
            self.configure(tmp, enabled=False, url=sink.url, tiers=["confirmed"])
            self.assertEqual(notify.Notifier().cycle()["sent"], 0, "off unless enabled")
            self.assertEqual(sink.got, [])
            self.configure(tmp, enabled=True, url=sink.url)
            self.assertEqual(notify.Notifier().cycle()["sent"], 0, "by default only the fused tier alerts")

            self.configure(tmp, enabled=True, url=sink.url, max_per_hour=2, page_url="http://localhost:8787",
                           tiers=["confirmed"])
            n = notify.Notifier()
            self.assertEqual(n.cycle(), {"sent": 1, "dropped": 0, "failed": 0},
                             "two neighbouring stations are one event; a daily alarm and a 50-minute-old one are not sent")
            body = sink.got[0]
            self.assertEqual(body["notice"], "research prototype, unverified alarm")
            self.assertIn("research prototype, unverified alarm", body["text"])
            self.assertIn("not measured yet", body["text"], "no precision was measured: the text says so")
            self.assertIsNone(body["precision"])
            self.assertEqual((body["event"]["level"], body["event"]["route"], body["event"]["direction"]),
                             ("confirmed", 80, "E"))
            self.assertEqual(sorted(body["event"]["stations"]), [1, 2])
            self.assertEqual((body["event"]["speed_mph"], body["event"]["usual_speed_mph"]), (18.0, 61.0))
            self.assertEqual(body["page"], "http://localhost:8787")
            self.assertEqual(n.cycle()["sent"], 0, "the same event is not sent again")
            self.assertEqual(notify.Notifier().cycle()["sent"], 0, "nor after a restart")
            self.assertEqual(len(sink.got), 1)

            # three more events at once: the hourly limit of 2 lets one through, two are written down as dropped
            common.append_jsonl(alarms, [alarm(10 + k, 2, "confirmed", 200.0 + 30 * k, now) for k in range(3)])
            n = notify.Notifier()
            self.assertEqual(n.cycle(), {"sent": 1, "dropped": 2, "failed": 0})
            self.assertEqual(n.cycle(), {"sent": 0, "dropped": 0, "failed": 0}, "dropped alerts are not sent later")
            self.assertEqual(len(sink.got), 2)

    def test_failed_alert_is_tried_again(self):
        from roadwatch import common, notify
        with TempData() as tmp, Sink() as sink:
            now = common.now_pacific()
            common.append_jsonl(os.path.join(tmp, "alarms.jsonl"), [alarm(1, 5, "confirmed", 10.0, now)])
            self.configure(tmp, enabled=True, url="http://127.0.0.1:9/nothing-listens-here", tiers=["confirmed"])
            n = notify.Notifier()
            self.assertEqual(n.cycle()["failed"], 1)
            n.cfg["url"] = sink.url
            self.assertEqual(n.cycle()["sent"], 1)

    def test_fused_tier_and_minimum_severity(self):
        from roadwatch import common, fuse, notify
        with TempData() as tmp, Sink() as sink:
            now = common.now_pacific()
            t = lambda m: common.fmt(now - dt.timedelta(minutes=m))
            base = {"tier": "fused", "type": "1183-Trfc Collision-Unkn Inj", "place": "I80 E / Somewhere", "route": 80,
                    "direction": "E", "measured_direction": "E", "lat": 37.8, "lon": -122.3, "district": 4,
                    "speed_mph": 12.0, "usual_speed_mph": 61.0, "lowest_speed_mph": 9.0, "queue_stations": 3,
                    "queue_km": 2.4, "slow_minutes": 25, "recovered": False, "cameras": [],
                    "alarm": {"minutes_after_log": 8, "first_level": "week", "strictest_level": "confirmed"}}
            events = [{**base, "id": "A", "time": t(20), "severity": "blocked"},
                      {**base, "id": "B", "time": t(20), "severity": "queue"},
                      {**base, "id": "C", "time": t(20), "severity": "slowing"},
                      {**base, "id": "D", "time": t(20), "severity": "no measurable effect", "alarm": None},
                      {**base, "id": "E", "time": t(200), "severity": "blocked"}]
            for e in events:
                e["severity_rank"] = fuse.RANK[e["severity"]]
            common.write_json(fuse.fused_path(), {"events": events})
            self.configure(tmp, enabled=True, url=sink.url)                 # defaults: fused tier, queue or worse
            n = notify.Notifier()
            self.assertEqual(n.cycle()["sent"], 2, "blocked and queue; not slowing, not the one logged 200 minutes ago")
            self.assertEqual(sorted(b["event"]["id"] for b in sink.got), ["A", "B"])
            body = [b for b in sink.got if b["event"]["id"] == "A"][0]
            self.assertTrue(body["text"].startswith("[research prototype, unverified alarm]"))
            for part in ("BLOCKED", "12 mph (usual 61)", "3 neighbouring station(s) slow over 2.4 km", "slow for 25 min",
                         "alarm (confirmed) 8 min after the log", "police log, not from roadwatch"):
                self.assertIn(part, body["text"])
            self.assertEqual(notify.Notifier().cycle()["sent"], 0, "once per collision, also after a restart")
            events[2]["severity"], events[2]["severity_rank"] = "queue", fuse.RANK["queue"]      # C got worse
            common.write_json(fuse.fused_path(), {"events": events})
            self.assertEqual(notify.Notifier().cycle()["sent"], 1, "a collision is alerted when it reaches the class")
            self.configure(tmp, enabled=True, url=sink.url, min_severity="blocked")
            common.write_json(fuse.fused_path(), {"events": [{**events[1], "id": "F"}, {**events[0], "id": "G"}]})
            self.assertEqual(notify.Notifier().cycle()["sent"], 1)
            self.assertEqual(sink.got[-1]["event"]["id"], "G")

    def test_rate_limit_takes_the_worst_class_first(self):
        """The file is in the page's order (largest delay now first); the alerts keep theirs."""
        from roadwatch import common, fuse, notify
        with TempData() as tmp, Sink() as sink:
            now = common.now_pacific()
            t = lambda m: common.fmt(now - dt.timedelta(minutes=m))
            base = {"tier": "fused", "type": "1183-Trfc Collision-Unkn Inj", "place": "I80 E / Somewhere", "route": 80,
                    "direction": "E", "lat": 37.8, "lon": -122.3, "district": 4, "speed_mph": 12.0,
                    "usual_speed_mph": 61.0, "lowest_speed_mph": 9.0, "queue_stations": 3, "queue_km": 2.4,
                    "slow_minutes": 25, "recovered": False, "cameras": [], "alarm": None}
            events = [{**base, "id": "Q-OLD", "time": t(50), "severity": "queue", "rank": 1, "delay_now_vh": 30.0},
                      {**base, "id": "Q-NEW", "time": t(10), "severity": "queue", "rank": 2, "delay_now_vh": 20.0},
                      {**base, "id": "B-OLD", "time": t(40), "severity": "blocked", "rank": 3, "delay_now_vh": 5.0},
                      {**base, "id": "B-NEW", "time": t(15), "severity": "blocked", "rank": None, "delay_now_vh": None}]
            for e in events:
                e["severity_rank"] = fuse.RANK[e["severity"]]
            common.write_json(fuse.fused_path(), {"events": events})
            self.configure(tmp, enabled=True, url=sink.url, max_per_hour=3)
            self.assertEqual(notify.Notifier().cycle(), {"sent": 3, "dropped": 1, "failed": 0})
            self.assertEqual([b["event"]["id"] for b in sink.got], ["B-NEW", "B-OLD", "Q-NEW"],
                             "blocked before queue, the newest first; the one left out is the oldest queue")

    def test_explained_events(self):
        """Sensor alerts read the explained events: road works and recurring congestion are never sent, and the
        tier "unexplained" sends the strong events that nothing explained."""
        from roadwatch import common, explain, notify
        with TempData() as tmp, Sink() as sink:
            now = common.now_pacific()
            t = common.fmt(now - dt.timedelta(minutes=10))
            base = {"time": t, "first_time": t, "route": 80, "direction": "E", "district": 4, "lat": 37.8, "lon": -122.3,
                    "speed_mph": 20.0, "usual_speed_mph": 60.0, "stations": [1], "score": 4.0, "incident": None,
                    "cameras": [], "cause": None, "sign": None, "works": None, "recurring": None}
            events = [
                {**base, "id": "A", "level": "confirmed", "place": "Route 80 E, a", "class_at_alarm": "recurring congestion",
                 "recurring": {"slow_days": 5, "days": 7, "is": True}, "unexplained_strong": False},
                {**base, "id": "B", "level": "confirmed", "place": "Route 80 E, b", "class_at_alarm": "road works",
                 "works": {"work": "Bridge Repair", "type": "Lane", "lanes_closed": "1", "in_place": t}, "unexplained_strong": False},
                {**base, "id": "C", "level": "confirmed", "place": "Route 80 E, c", "class_at_alarm": "queue of an incident downstream",
                 "cause": {"type": "1183-Trfc Collision-Unkn Inj", "logged": t, "rule": "head", "km": 6.2, "collision": True},
                 "unexplained_strong": False},
                {**base, "id": "D", "level": "month", "place": "Route 80 E, d", "class_at_alarm": "unexplained",
                 "unexplained_strong": True},
                {**base, "id": "E", "level": "month", "place": "Route 80 E, e", "class_at_alarm": "collision logged",
                 "cause": {"type": "1183-Trfc Collision-Unkn Inj", "logged": t, "rule": "near", "km": 0.4, "collision": True},
                 "unexplained_strong": False}]
            common.write_json(explain.events_path(), {"events": events})
            self.configure(tmp, enabled=True, url=sink.url, tiers=["confirmed", "unexplained"])
            self.assertEqual(notify.Notifier().cycle()["sent"], 2)
            got = {b["event"]["id"]: b for b in sink.got}
            self.assertEqual(sorted(got), ["C", "D"], "not the recurring one, not the road works, not the plain monthly one")
            self.assertIn("Class: queue of an incident downstream: 1183-Trfc Collision-Unkn Inj", got["C"]["text"])
            self.assertIn("6.2 km downstream of the queue head", got["C"]["text"])
            self.assertIn("Class: UNEXPLAINED", got["D"]["text"])
            self.assertEqual(got["D"]["event"]["class_at_alarm"], "unexplained")

    def test_formats(self):
        from roadwatch import notify
        e = {"id": "x", "time": "2026-12-30 12:35", "first_time": "2026-12-30 12:30", "level": "confirmed", "route": 60,
             "direction": "W", "district": 7, "place": "Route 60 W, PHILLIPS RANCH (postmile 28.0)", "lat": 34.03,
             "lon": -117.76, "speed_mph": 15.2, "usual_speed_mph": 54.0, "stations": [1, 2], "score": 4.1,
             "incident": {"type": "1183-Trfc Collision-Unkn Inj", "logged": "2026-12-30 12:31", "km": 0.4,
                          "same_route": True},
             "cameras": [{"url": "https://cwwp2.dot.ca.gov/data/d7/cctv/image/x/x.jpg", "name": "x", "km": 0.3}]}
        prec = {"settled_events": 14, "with_collision": 5, "with_any_incident": 6, "share_collision": 5 / 14,
                "interval_collision": [0.14, 0.64], "period": None}
        cfg = {**notify.DEFAULTS, "url": "https://example.org/hook"}
        url, body = notify.request_of(e, {**cfg, "format": "discord"}, prec)
        self.assertEqual(list(body), ["content"])
        self.assertTrue(body["content"].startswith("[research prototype, unverified alarm]"))
        for part in ("Route 60 W", "15 mph, usual 54 mph", "5 of 14", "1183-Trfc Collision-Unkn Inj", "Image: Caltrans",
                     "https://cwwp2.dot.ca.gov/data/d7/cctv/image/x/x.jpg", "http://localhost:8787"):
            self.assertIn(part, body["content"])
        url, body = notify.request_of(e, {**cfg, "format": "telegram", "url": "", "telegram_bot_token": "T",
                                          "telegram_chat_id": "42"}, None)
        self.assertEqual(url, "https://api.telegram.org/botT/sendMessage")
        self.assertEqual(body["chat_id"], "42")
        self.assertIn("research prototype, unverified alarm", body["text"])
        url, body = notify.request_of(e, cfg, prec)
        self.assertEqual(body["precision"]["settled_events"], 14)
        self.assertEqual(body["cameras"], ["https://cwwp2.dot.ca.gov/data/d7/cctv/image/x/x.jpg"])
        self.assertEqual(body["incident"]["type"], "1183-Trfc Collision-Unkn Inj")


if __name__ == "__main__":
    unittest.main()
