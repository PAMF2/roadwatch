"""The fused tier: impact measures and severity classes of a logged collision, with fixed thresholds."""
import datetime as dt
import unittest

import numpy as np

from helpers import TempData

nan = np.nan


class Impact(unittest.TestCase):
    def setUp(self):
        from roadwatch import fuse
        self.fuse = fuse
        self.pm = np.array([10.0, 10.5, 11.5])               # three stations in road order
        self.U = np.full((6, 3), 60.0, np.float32)

    def measure(self, rows):
        return self.fuse.impact(np.array(rows, np.float32), self.U, self.pm)

    def test_classes(self):
        free = [[62, 61, 60]] * 6
        self.assertEqual(self.measure(free)["severity"], "no measurable effect")
        m = self.measure([[62, 61, 60], [62, 47, 60], [62, 61, 60], [62, 61, 60], [62, 61, 60], [62, 61, 60]])
        self.assertEqual((m["severity"], m["slow_minutes"], m["recovered"], m["lowest_speed_mph"]),
                         ("slowing", 5, True, 47.0), "one station at 78% of usual on one step")
        m = self.measure([[62, 61, 60], [62, 45, 44], [62, 40, 41], [62, 61, 60], [62, 61, 44], [62, 61, 45]])
        self.assertEqual((m["severity"], m["longest_queue_stations"], m["longest_queue_km"]), ("queue", 2, 1.6),
                         "two neighbouring stations slow at once: 1 mile = 1.6 km from first to last")
        self.assertEqual((m["queue_stations"], m["slow_minutes"], m["recovered"]), (1, 20, False))
        self.assertEqual((m["speed_mph"], m["usual_speed_mph"]), (45.0, 60.0), "the slowest station now")
        m = self.measure([[62, 61, 60], [62, 28, 60], [62, 29, 60], [62, 61, 60], [62, 61, 60], [62, 61, 60]])
        self.assertEqual(m["severity"], "queue", "one station under half of usual for two steps")
        m = self.measure([[62, 61, 60], [62, 12, 60], [62, 14, 60], [62, 30, 60], [62, 61, 60], [62, 61, 60]])
        self.assertEqual((m["severity"], m["recovered"], m["lowest_speed_mph"]), ("blocked", True, 12.0))
        self.assertEqual(m["severity_now"], "no measurable effect", "the class now goes down when the queue clears")
        m = self.measure([[62, 61, 60], [62, 12, 60], [62, 14, 60], [62, 30, 60], [62, 45, 44], [62, 46, 45]])
        self.assertEqual((m["severity"], m["severity_now"]), ("blocked", "queue"), "worst since the log, and now")
        m = self.measure([[62, 61, 60], [62, 12, 60], [62, 61, 60], [62, 14, 60], [62, 61, 60], [62, 61, 60]])
        self.assertEqual(m["severity"], "slowing", "15 mph or less, but never on two steps in a row")

    def test_missing_values(self):
        self.assertIsNone(self.measure([[nan, nan, nan]] * 6), "nothing measuring: no impact is claimed")
        # the middle station is not measuring: its neighbours count as neighbours of each other
        m = self.measure([[62, nan, 60], [45, nan, 44], [62, nan, 60], [62, nan, 60], [62, nan, 60], [62, nan, 60]])
        self.assertEqual((m["severity"], m["longest_queue_stations"], m["stations_measuring"]), ("queue", 2, 2))


class Build(unittest.TestCase):
    def test_logged_collision(self):
        from roadwatch import common, detect, fuse
        from roadwatch.collect import incident_row
        with TempData():
            det = detect.Detector(download=False)
            S = det.S
            j = int(np.nonzero((S.district.values == 4) & S.lat.notna().values & (S.fwy.values == 80))[0][0])
            s = S.iloc[j]
            day = common.day_of(dt.date(2026, 12, 30))
            det.day("obs", day)[96:150, j] = 100                       # 08:00 to 12:30
            det.day("speed", day)[96:150, j] = 62.0
            det.day("speed", day)[110:114, j] = 10.0                   # 09:10 to 09:25: stopped
            det._usual[day] = {"speed": np.full((common.DAY, len(S)), 60.0, np.float32)}
            newest = day * common.DAY + 149
            place = f"I{int(s.fwy)} {s['dir']} / Somewhere"
            incidents = [incident_row("C1", "1183-Trfc Collision-Unkn Inj", "2026-12-30 09:07", float(s.lat) + 0.002,
                                      float(s.lon), place, "2026-12-30 09:08"),
                         incident_row("C2", "1182-Trfc Collision-No Inj", "2026-12-30 11:00", float(s.lat) + 0.002,
                                      float(s.lon), place, "2026-12-30 11:01"),
                         incident_row("C3", "1183-Trfc Collision-Unkn Inj", "2026-12-30 09:07", 36.0, -117.0,
                                      "Sr999 N", "2026-12-30 09:08"),
                         incident_row("C4", "1183-Trfc Collision-Unkn Inj", "2026-12-30 09:07", float(s.lat), float(s.lon),
                                      "Main St / 1st Ave", "2026-12-30 09:08"),
                         incident_row("H1", "1125-Traffic Hazard", "2026-12-30 09:07", float(s.lat), float(s.lon), place,
                                      "2026-12-30 09:08")]
            alarms = [{"station": int(s.id), "alarm_time": "2026-12-30 09:20", "time": "2026-12-30 09:15", "level": "week"},
                      {"station": int(s.id), "alarm_time": "2026-12-30 09:25", "time": "2026-12-30 09:20", "level": "confirmed"},
                      {"station": int(s.id), "alarm_time": "2026-12-30 07:00", "time": "2026-12-30 06:55", "level": "day"}]
            ev = fuse.build(det, incidents, alarms, None, ["confirmed", "month", "week", "day"], newest)
            self.assertEqual([e["id"] for e in ev], ["C1", "C2"],
                             "only collisions whose road text names a route with stations within 3 km; worst first")
            c1, c2 = ev
            self.assertEqual((c1["severity"], c1["lowest_speed_mph"], c1["slow_minutes"], c1["recovered"]),
                             ("blocked", 10.0, 20, True))
            self.assertEqual((c1["speed_mph"], c1["usual_speed_mph"], c1["queue_stations"]), (62.0, 60.0, 0))
            self.assertEqual(c1["alarm"], {"minutes_after_log": 13, "first_level": "week", "strictest_level": "confirmed"})
            self.assertEqual((c2["severity"], c2["alarm"]), ("no measurable effect", None))
            self.assertEqual(c1["tier"], "fused")
            s_ = fuse.summary(ev, "2026-12-30 12:30")
            self.assertEqual((s_["collisions"], s_["by_severity"]["blocked"], s_["with_sensor_alarm"], s_["measured"]),
                             (2, 1, 1, 2))
            self.assertEqual(fuse.summary(ev, "2026-12-30 11:30")["collisions"], 1, "the 11:00 collision is not settled yet")
            late = fuse.build(det, [incident_row("C9", "1183-Trfc Collision-Unkn Inj", "2026-12-30 12:40", float(s.lat),
                                                 float(s.lon), place, "2026-12-30 12:41")], [], None, [], newest)
            self.assertEqual(late[0]["severity"], "waiting for data")


if __name__ == "__main__":
    unittest.main()
