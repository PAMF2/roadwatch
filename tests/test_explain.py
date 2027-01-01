"""Explanations of alarm events (head and tail, causes, class), the two extra feeds and the budget tracker."""
import datetime as dt
import os
import unittest

import numpy as np

from helpers import FIXTURES, TempData


class Feeds(unittest.TestCase):
    def test_lane_closures(self):
        from roadwatch import context
        with open(os.path.join(FIXTURES, "lcs_sample.json"), encoding="utf-8") as f:
            rows = context.parse_closures(f.read())
        self.assertEqual(len(rows), 3, "the cancelled closure and the ramp closure are left out")
        open_, done, planned = rows
        self.assertEqual((open_["route"], open_["directions"], open_["in_place"], open_["picked_up"]),
                         (17, ["S"], "2026-12-30 00:11", None))
        self.assertEqual(context.active_span(open_), ("2026-12-30 00:11", "9999"), "in place, end not given")
        self.assertEqual(context.active_span(done), ("2026-12-30 00:11", "2026-12-30 07:57"),
                         "from the crew's 'in place' to its 'picked up', not the scheduled window")
        self.assertIsNone(context.active_span(planned), "scheduled only: never reported in place")

    def test_message_signs(self):
        from roadwatch import context
        with open(os.path.join(FIXTURES, "cms_sample.json"), encoding="utf-8") as f:
            rows = context.parse_signs(f.read())
        self.assertEqual([r["message"] for r in rows],
                         ["INCIDENT / W118 TOPANGA CYN / 3 LT LANES BLKD",
                          "HARRY BRIDGES / BLVD FLOODED / PORT TRUCKS / USE PCH / AUTOS ALT ROUTES"],
                         "the slogan, the blank sign and the travel times are not incident texts")
        self.assertEqual((rows[0]["route"], rows[0]["direction"]), (5, "N"))


class Steady:
    """A recurrence table that answers the same for every station."""

    def __init__(self, slow, days):
        self.answer, self.dates = (slow, days), []

    def slow_days(self, day, step, col, speed):
        return self.answer


class Explain(unittest.TestCase):
    def setUp(self):
        from roadwatch import common, detect, explain
        self.tmp = TempData()
        self.tmp.__enter__()
        self.det = det = detect.Detector(download=False)
        S, road = det.S, explain.Road(det.S)
        chain = road.chain[(80, "E")]
        s = road.s[chain]
        # three neighbouring stations, and a fourth 4 to 9 km further down the road (and more than 3 km away)
        for i in range(len(chain) - 4):
            if max(np.diff(s[i:i + 3])) > 3:
                continue
            far = [j for j in range(i + 3, len(chain)) if 4 <= s[j] - s[i + 2] <= 9]
            if far and s[i + 3] - s[i + 2] > 0.3:
                break
        self.tail, self.mid, self.head, self.next, self.far = (int(chain[k]) for k in (i, i + 1, i + 2, i + 3, far[0]))
        self.up = int(chain[i - 1]) if i else None
        self.road, self.S = road, S
        self.day = common.day_of(dt.date(2026, 12, 30))
        det.day("obs", self.day)[96:150] = 100
        det.day("speed", self.day)[96:150] = 62.0
        det.day("speed", self.day)[119:126, [self.tail, self.mid, self.head]] = 25.0       # slow from 09:55 to 10:30
        det._usual[self.day] = {"speed": np.full((common.DAY, len(S)), 60.0, np.float32)}
        self.newest = self.day * common.DAY + 149                                           # data to 12:30

    def tearDown(self):
        self.tmp.__exit__(None, None, None)

    def event(self):
        from roadwatch.detect import build_events
        s = self.S.iloc[self.mid]
        a = {"station": int(s.id), "district": int(s.district), "time": "2026-12-30 10:00", "alarm_time": "2026-12-30 10:05",
             "level": "month", "score": 2.0, "speed_mph": 25.0, "usual_speed_mph": 60.0, "route": 80, "direction": "E",
             "abs_pm": float(s.abs_pm), "lat": float(s.lat), "lon": float(s.lon), "name": s["name"]}
        return build_events([a], ["confirmed", "month", "week", "day"])

    def incident(self, col, logged, kind="1183-Trfc Collision-Unkn Inj", place="I80 E / Somewhere"):
        from roadwatch.collect import incident_row
        s = self.S.iloc[col]
        return incident_row(f"X{col}{logged[-5:]}", kind, logged, float(s.lat), float(s.lon), place, logged)

    def run_(self, incidents=(), closures=(), signs=(), recurrence=None):
        from roadwatch import explain
        ev = explain.explain(self.det, self.event(), list(incidents), list(closures), list(signs),
                             recurrence or Steady(0, 7), ["confirmed", "month", "week", "day"], self.newest)
        return ev[0]

    def test_head_tail_and_unexplained(self):
        e = self.run_()
        ids = self.S.id.values
        self.assertEqual((e["head"]["station"], e["tail"]["station"]), (int(ids[self.head]), int(ids[self.tail])),
                         "the head is the most downstream slow station (eastbound: the largest postmile)")
        self.assertEqual(e["queue_stations"], 3)
        self.assertEqual((e["class"], e["class_at_alarm"], e["unexplained_strong"]), ("unexplained", "unexplained", True))
        self.assertEqual(e["follow"], {"settled": True, "incident_later": None, "nearby": False, "at_place": None,
                                       "recovered_after_min": 35},
                         "slow until 10:30, back to normal on two steps by 10:40")

    def test_queue_of_an_incident_downstream(self):
        e = self.run_([self.incident(self.far, "2026-12-30 08:30")])
        self.assertEqual((e["class"], e["cause"]["rule"], e["cause"]["minutes_after_event"]),
                         ("queue of an incident downstream", "head", -95))
        self.assertTrue(4 <= e["cause"]["km"] <= 9)
        self.assertEqual((e["collision_near"], e["collision_any_rule"], e["unexplained_strong"]), (False, True, False))
        # the same place, but logged for the other direction, or more than two hours before: not a cause
        self.assertEqual(self.run_([self.incident(self.far, "2026-12-30 08:30", place="I80 W / Somewhere")])["class"], "unexplained")
        self.assertEqual(self.run_([self.incident(self.far, "2026-12-30 07:30")])["class"], "unexplained")

    def test_near_rule_and_what_was_known_at_the_alarm(self):
        e = self.run_([self.incident(self.mid, "2026-12-30 09:50")])
        self.assertEqual((e["class"], e["cause"]["rule"], e["collision_near"]), ("collision logged", "near", True))
        e = self.run_([self.incident(self.mid, "2026-12-30 09:50", kind="1125-Traffic Hazard")])
        self.assertEqual(e["class"], "other incident logged")
        e = self.run_([self.incident(self.mid, "2026-12-30 09:50", kind="1125-Traffic Hazard"),
                       self.incident(self.far, "2026-12-30 09:30")])
        self.assertEqual(e["class"], "queue of an incident downstream", "a collision ahead outranks a hazard nearby")
        # logged 30 minutes after the alarm: explained now, nothing logged nearby when the alarm came out
        e = self.run_([self.incident(self.mid, "2026-12-30 10:35")])
        self.assertEqual((e["class"], e["class_at_alarm"], e["unexplained_strong"]), ("collision logged", "unexplained", True))
        self.assertEqual((e["follow"]["incident_later"]["minutes_after_event"], e["follow"]["incident_later"]["collision"]), (30, True))

    def test_followed_at_the_place_is_narrower_than_the_wide_rule(self):
        here = self.incident(self.mid, "2026-12-30 10:35")
        f = self.run_([here])["follow"]
        self.assertEqual((f["at_place"]["minutes_after_event"], f["at_place"]["collision"], f["at_place"]["id"]),
                         (30, True, here["id"]))
        self.assertIsNotNone(self.run_([dict(here, direction=None)])["follow"]["at_place"], "the log gave no direction")
        # each of these is an incident logged later under the wide rule, and none is at the place;
        # `nearby` is the wide rule without its head rule (what the chance reference can be compared with)
        for why, nearby, r in (
                ("logged for the other direction", True, self.incident(self.mid, "2026-12-30 10:35", place="I80 W / Somewhere")),
                ("75 minutes after the alarm", True, self.incident(self.mid, "2026-12-30 11:20")),
                ("1.7 km away on the same route", True, dict(here, lat=here["lat"] + 0.015)),
                ("down the road, found by the head rule", False, self.incident(self.far, "2026-12-30 10:35"))):
            f = self.run_([r])["follow"]
            self.assertIsNotNone(f["incident_later"], why)
            self.assertIsNone(f["at_place"], why)
            self.assertEqual(f["nearby"], nearby, why)

    def test_chance_reference_counts_places_without_an_alarm(self):
        from roadwatch import common, explain
        e = self.run_()                                        # nothing logged: unexplained, strong, alarm at 10:05
        S, ids = self.S, self.S.id.values
        lat, lon, route, way = S.lat.values, S.lon.values, S.fwy.values, S["dir"].values
        known = int(self.road.chain[(5, "N")][0])              # an incident logged there just before: not a quiet place
        rang, dark, rang_early = (int(c) for c in self.road.chain[(101, "N")][:3])
        self.det.day("obs", self.day)[120, dark] = 0           # not measuring at the alarm's step
        for back in (1, 2, 5, 7):                              # the event's station measured on 29, 28, 25 and 23 December
            self.det.day("obs", self.day - back)[120, self.mid] = 100
        # alarms as the detector keeps them: station, start of the step (the alarm comes out 5 minutes later), tier
        stamps = [(int(ids[rang]), "2026-12-30 09:25", "month"), (int(ids[rang_early]), "2026-12-30 07:55", "day"),
                  (int(ids[self.mid]), "2026-12-25 09:35", "week")]
        log = [self.incident(self.far, "2026-12-30 10:35"),                       # 30 minutes after, down the road
               self.incident(known, "2026-12-30 10:00", place="I5 N / Somewhere"),
               self.incident(known, "2026-12-23 00:10", place="I5 N / Somewhere"),  # the stored log starts here
               self.incident(self.mid, "2026-12-28 10:00"),                       # Monday: known at 10:05, not a moment
               self.incident(self.mid, "2026-12-29 10:35")]                       # Tuesday: followed at the place
        c = explain.chance_reference(self.det, [e], stamps, log, self.newest)
        ok = np.isfinite(lat)
        ok[[self.mid, rang, dark]] = False                     # the event's own station, an alarm 35 minutes before, no data
        ok &= ~((route == 5) & (common.metres(lat, lon, lat[known], lon[known]) <= 3000))
        d = common.metres(lat, lon, lat[self.far], lon[self.far])
        near = ok & (route == 80) & (d <= 3000)
        here = near & (d <= 800) & (way == "E")
        o = c["other_stations"]
        self.assertGreaterEqual(int(here.sum()), 1)
        self.assertEqual((o["moments"], o["at_place"], o["nearby"]), (int(ok.sum()), int(here.sum()), int(near.sum())),
                         "a station that alarmed more than an hour before still counts")
        self.assertAlmostEqual(o["share_at_place"], here.sum() / ok.sum())
        self.assertEqual(c["other_days"], {"moments": 2, "at_place": 1, "nearby": 1, "share_at_place": None, "share_nearby": None},
                         "Tuesday 29 (followed) and Wednesday 23 (nothing); not Monday 28 (an entry was known), not "
                         "Friday 25 (an alarm 25 minutes before), not Thursday 24 (no stored data), not the weekend; "
                         "two moments are too few for a share")

    def test_road_works_recurrence_and_sign(self):
        a, b = self.S.iloc[self.tail], self.S.iloc[self.head]
        works = {"id": "W", "route": 80, "directions": ["E"], "begin": [float(a.lat), float(a.lon)],
                 "end": [float(b.lat), float(b.lon)], "type": "Lane", "work": "Bridge Repair", "facility": "Mainline",
                 "lanes_closed": "1", "start": "2026-12-30 09:00", "end_time": "2026-12-30 15:00",
                 "in_place": "2026-12-30 09:20", "picked_up": None}
        e = self.run_(closures=[works])
        self.assertEqual((e["class"], e["works"]["work"], e["unexplained_strong"]), ("road works", "Bridge Repair", False))
        self.assertEqual(self.run_(closures=[dict(works, in_place=None)])["class"], "unexplained", "planned, never in place")
        self.assertEqual(self.run_(closures=[dict(works, directions=["W"])])["class"], "unexplained")
        self.assertEqual(self.run_(closures=[dict(works, picked_up="2026-12-30 09:40")])["class"], "unexplained")
        e = self.run_(recurrence=Steady(3, 7))
        self.assertEqual((e["class"], e["recurring"]), ("recurring congestion", {"slow_days": 3, "days": 7, "is": True}))
        self.assertEqual(self.run_(recurrence=Steady(2, 7))["class"], "unexplained")
        self.assertEqual(self.run_(closures=[works], recurrence=Steady(5, 7))["class"], "road works")
        t = self.S.iloc[self.tail]
        sign = {"id": "S", "route": 80, "direction": "E", "lat": float(t.lat), "lon": float(t.lon), "name": "sign",
                "message": "ACCIDENT AHEAD / LEFT LANE BLKD", "since": "2026-12-30 09:50", "until": "2026-12-30 10:20"}
        e = self.run_(signs=[sign])
        self.assertEqual((e["class"], e["cause"], e["sign"]["message"]), ("other incident logged", None, sign["message"]))
        self.assertEqual(self.run_(signs=[dict(sign, since="2026-12-30 10:30", until="2026-12-30 10:50")])["class"], "unexplained")
        n = self.S.iloc[self.far]
        self.assertEqual(self.run_(signs=[dict(sign, lat=float(n.lat), lon=float(n.lon))])["class"], "unexplained",
                         "a sign downstream of the queue does not explain it")

    def test_summary_and_alert_filter(self):
        from roadwatch import common, explain, notify
        e1 = self.run_([self.incident(self.mid, "2026-12-30 10:35")])
        e2 = self.run_(recurrence=Steady(4, 7))
        s = explain.summary([e1, e2], {"month": [e1, e2]}, "2026-12-30 12:30")
        m = s["tiers"]["month"]
        self.assertEqual((m["events"], m["collision_near"], m["explained"], m["classes"]["recurring congestion"]), (2, 1, 2, 1))
        u = s["unexplained_strong"]
        self.assertEqual((u["events"], u["incident_logged_later"], u["minutes_to_entry_median"]), (1, 1, 30.0))
        self.assertEqual((u["followed_at_place"], u["collision_at_place"]), (1, 1))
        far = self.run_([self.incident(self.far, "2026-12-30 10:35")])
        u = explain.summary([e1, far], {}, "2026-12-30 12:30")["unexplained_strong"]
        self.assertEqual((u["events"], u["incident_logged_later"], u["followed_nearby"], u["followed_at_place"]), (2, 2, 1, 1),
                         "logged later down the road counts under the wide rule only, not under its 3 km part")
        self.assertIn("Class: recurring congestion: this slow at this time on 4 of the last 7 days", notify.class_text(e2))
        self.assertIn("UNEXPLAINED", notify.class_text(e1))
        self.assertIn("recurring congestion", explain.NOT_ALERTED)
        self.assertIn("road works", explain.NOT_ALERTED)


class Tracker(unittest.TestCase):
    def test_thresholds_follow_the_last_seven_days(self):
        from roadwatch import common, detect, drift
        with TempData():
            day = common.day_of(dt.date(2026, 12, 30))
            x = np.linspace(-5, 5, 100001).astype(np.float32).reshape(1, -1)     # uniform scores
            for d in (1, 2, 3):
                drift.save_hist(day - d, x)
            self.assertIsNone(drift.thresholds(day, {"week": 0.01}), "three days are not enough history")
            for d in (4, 5, 6, 7, 8):
                drift.save_hist(day - d, x + 1.0)
            t = drift.thresholds(day, {"day": 0.10, "week": 0.01})
            self.assertEqual(len(t["days"]), 7)
            ref = np.concatenate([x.ravel()] * 3 + [x.ravel() + 1.0] * 4)
            for level, share in (("day", 0.10), ("week", 0.01)):
                self.assertAlmostEqual(t["thresholds"][level], float(np.quantile(ref, 1 - share)), delta=0.01)
                self.assertAlmostEqual(float((ref >= t["thresholds"][level]).mean()), share, delta=0.001)
            det = detect.Detector(download=False)
            det.shares = {"week": 0.01}
            tier = {"name": "week", "min_score": 0.6}
            Sc = np.zeros((4, 3), np.float32)
            moved = det.tier_scores(tier, Sc, day * common.DAY + 10, day * common.DAY + 14)
            self.assertAlmostEqual(float(moved[0, 0]), 0.6 - t["thresholds"]["week"], places=4,
                                   msg="a score at the tracked threshold stands at the fixed one")
            self.assertIs(det.tier_scores({"name": "confirmed", "min_score": 3.78}, Sc, day * common.DAY, day * common.DAY + 4), Sc,
                          "a tier without a share keeps its fixed threshold")


if __name__ == "__main__":
    unittest.main()
