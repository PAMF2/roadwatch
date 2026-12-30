"""The detector writes each alarm once; the tier rules and the merging into events do what they say."""
import os
import unittest

import numpy as np

from helpers import TempData, equality_case


def read(p):
    with open(p, "rb") as f:
        return f.read()


class Idempotence(unittest.TestCase):
    def test_second_cycle_changes_nothing(self):
        from roadwatch import detect
        from roadwatch.model import Model
        with TempData() as tmp:
            M = Model()
            for t in M.tiers:                     # low thresholds, so that the two hours hold many alarms
                t["min_score"] = -3.0 if t["name"] != "confirmed" else -2.0
            M.tiers[0]["confirm"] = {"neighbour_score": -3.0, "speed_ratio_max": 0.98}
            det = detect.Detector(M, download=False)
            day, usual, *_ = equality_case(tmp, det.S)
            det._usual[day] = usual
            first = det.update()
            alarms = os.path.join(tmp, "alarms.jsonl")
            self.assertGreater(first["alarms"], 50)
            self.assertGreater(first["by_level"].get("confirmed", 0), 0)
            before = read(alarms)
            keys = [(a["station"], a["time"], a["level"]) for a in detect.read_jsonl(alarms)]
            self.assertEqual(len(keys), len(set(keys)), "no alarm twice")

            again = det.update()                  # the same detector, nothing new
            self.assertEqual((again["files"], again["alarms"]), (0, 0))
            self.assertEqual(read(alarms), before)

            det2 = detect.Detector(M, download=False)          # a restart
            det2._usual[day] = usual
            self.assertEqual(det2.update()["alarms"], 0)
            self.assertEqual(read(alarms), before)

            os.remove(os.path.join(tmp, "state", "state.json"))  # a crash before the state was saved
            det3 = detect.Detector(M, download=False)
            det3._usual[day] = usual
            r = det3.update()
            self.assertGreater(r["files"], 0)
            self.assertEqual(r["alarms"], 0, "everything is scored again, nothing is written again")
            self.assertEqual(read(alarms), before)


class Tiers(unittest.TestCase):
    def test_rules(self):
        from roadwatch.model import onsets, tier_alarms
        nan = np.nan
        # stations: 0 (downstream neighbour 1), 1, 2 (no neighbour), 3 (upstream neighbour 1)
        Sc = np.array([[0.0, 0.0, 0.0, 0.0],
                       [0.0, 0.6, 0.0, 0.0],
                       [2.0, 0.0, 2.0, 0.0],
                       [2.0, nan, 2.0, 2.0],
                       [2.0, 0.0, 2.0, 2.0]], np.float32)
        own = np.array([0, 2, 3])
        up1, dn1 = np.array([-1, -1, 1]), np.array([1, -1, -1])
        V = np.array([[60, 60, 60, 60], [60, 60, 60, 60], [30, 60, 30, 60], [30, 60, 30, 50], [30, 60, 30, 30]], np.float32)
        U = np.full((5, 4), 60.0, np.float32)
        O = np.array([[.05, .05, .05, .05], [.05, .05, .05, .05], [.20, .05, .20, .05], [.20, .05, .20, .05],
                      [.20, .12, .20, .05]], np.float32)
        args = (Sc, own, up1, dn1, V, U, O)
        plain = tier_alarms({"min_score": 1.5}, *args)
        self.assertEqual(np.argwhere(plain).tolist(), [[2, 0], [2, 1], [3, 2]], "one alarm per run, at its first step")
        self.assertEqual(np.argwhere(tier_alarms({"min_score": 1.5, "persist": 2}, *args)).tolist(),
                         [[3, 0], [3, 1], [4, 2]])
        # speed at most 60% of usual at the first step of the run: stations 0 and 2 pass, station 3 (50 of 60) fails,
        # and its run gives no alarm later either, although its speed is 30 one step on
        self.assertEqual(np.argwhere(tier_alarms({"min_score": 1.5, "confirm": {"speed_ratio_max": 0.6}}, *args)).tolist(),
                         [[2, 0], [2, 1]])
        # a first neighbour over 0.5 within the last 3 steps: station 1 (0.6 at row 1) is next to stations 0 and 3
        self.assertEqual(np.argwhere(tier_alarms({"min_score": 1.5, "confirm": {"neighbour_score": 0.5}}, *args)).tolist(),
                         [[2, 0], [3, 2]])
        self.assertEqual(np.argwhere(tier_alarms({"min_score": 1.5, "confirm": {"neighbour_score": 0.5,
                                                                                "neighbour_steps": 1}}, *args)).tolist(), [])
        # occupancy step against the next station: 0.20 - 0.05 downstream of station 0; station 2 has no neighbour;
        # station 3 has nothing downstream and its upstream neighbour holds less than it does
        self.assertEqual(np.argwhere(tier_alarms({"min_score": 1.5, "confirm": {"occupancy_step": 0.05}}, *args)).tolist(),
                         [[2, 0]])
        # fall of at least 20 mph from the highest of the three steps before
        self.assertEqual(np.argwhere(tier_alarms({"min_score": 1.5, "confirm": {"speed_fall_mph": 20}}, *args)).tolist(),
                         [[2, 0], [2, 1]])
        runs = onsets(np.array([[0], [1], [1], [0], [0], [0], [0], [0], [0], [1], [0], [1]], bool))
        self.assertEqual(np.nonzero(runs[:, 0])[0].tolist(), [1, 9], "a run ends after 6 quiet steps; 11 continues 9")


class Events(unittest.TestCase):
    def alarm(self, station, t, level, pm, route=80, direction="E"):
        return {"station": station, "district": 4, "time": t, "alarm_time": t, "level": level, "score": 1.0,
                "speed_mph": 20.0, "usual_speed_mph": 60.0, "route": route, "direction": direction, "abs_pm": pm,
                "lat": 37.8, "lon": -122.3, "name": f"station {station}"}

    def test_merge(self):
        from roadwatch.detect import build_events
        order = ["confirmed", "month", "week", "day"]
        A = [self.alarm(1, "2026-12-30 10:00", "day", 10.0),
             self.alarm(2, "2026-12-30 10:10", "week", 11.0),          # neighbour, 10 min later: same event
             self.alarm(2, "2026-12-30 10:20", "confirmed", 11.0),     # stricter level later: same event
             self.alarm(3, "2026-12-30 10:10", "day", 30.0),           # same road, 19 miles away: another event
             self.alarm(4, "2026-12-30 10:10", "day", 10.5, direction="W"),   # other direction: another event
             self.alarm(1, "2026-12-30 11:30", "day", 10.0)]           # much later: another event
        ev = build_events(A, order)
        self.assertEqual(len(ev), 4)
        big = [e for e in ev if len(e["stations"]) == 2][0]
        self.assertEqual((big["level"], big["time"], big["first_time"], big["station"]),
                         ("confirmed", "2026-12-30 10:20", "2026-12-30 10:00", 2))
        self.assertEqual(big["levels"], ["confirmed", "week", "day"])
        self.assertIn("Route 80 E", big["place"])
        self.assertEqual(len(build_events(A, order, only="day")), 4)
        self.assertEqual(len(build_events(A, order, only="confirmed")), 1)


if __name__ == "__main__":
    unittest.main()
