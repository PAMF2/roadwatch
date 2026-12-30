"""The three parsers on saved samples of the real feeds (fetched 2026-12-30)."""
import datetime as dt
import os
import unittest

import numpy as np

from helpers import FIXTURES


class Parsers(unittest.TestCase):
    def test_live_file(self):
        from roadwatch.detect import parse_live_file
        ts, d = parse_live_file(os.path.join(FIXTURES, "D05_20261230100000.gz"))
        self.assertEqual(ts, dt.datetime(2026, 12, 30, 10, 0))
        self.assertEqual(len(d), 586)
        first = d.iloc[0]
        self.assertEqual(int(first.id), 500010011)
        self.assertEqual(float(first.flow), 27.0)
        self.assertAlmostEqual(float(first.occ), 0.0351)
        self.assertAlmostEqual(float(first.speed), 64.4)
        self.assertEqual(float(first.obs), 0.0)
        self.assertEqual(float(d.obs.max()), 100.0)
        self.assertTrue(np.isnan(d[d.id == 500010053].speed.values[0]), "an empty speed stays missing")

    def test_incident_feed(self):
        from roadwatch.collect import parse_incidents, road_of
        with open(os.path.join(FIXTURES, "chp_sample.kml"), encoding="utf-8") as f:
            rows = parse_incidents(f.read(), first_seen="2026-12-30 12:24")
        self.assertEqual(len(rows), 6)
        by = {r["id"]: r for r in rows}
        r = by["261230ST0183"]
        self.assertEqual((r["type"], r["collision"], r["logged"]), ("1182-Trfc Collision-No Inj", True, "2026-12-30 11:19"))
        self.assertEqual((r["route"], r["direction"], r["place"]), (99, "S", "Sr99 S / Mariposa Rd Ofr"))
        self.assertAlmostEqual(r["lat"], 37.939645)
        self.assertAlmostEqual(r["lon"], -121.23484)
        self.assertFalse(by["261230CH0076"]["collision"])
        self.assertIsNone(by["261230CH0076"]["route"])
        self.assertEqual(set(rows[0]), {"id", "type", "collision", "logged", "first_seen", "lat", "lon", "place",
                                        "route", "direction"}, "nothing else of the feed is kept")
        self.assertEqual(road_of("I10 W WO / HAVEN AVE"), (10, "W"))
        self.assertEqual(road_of("Struve Rd / Sr1"), (1, None))
        self.assertEqual(road_of("Us101 At 129 West"), (101, None))
        self.assertEqual(road_of("County Rd 95 / Cr27"), (None, None))

    def test_archive_file(self):
        from roadwatch.profile import parse_archive_file
        z = parse_archive_file(os.path.join(FIXTURES, "d05_text_station_5min_2026_12_09.txt.gz"), dt.date(2026, 12, 9))
        self.assertEqual(z["speed"].shape[0], 288)
        self.assertEqual(len(z["ids"]), z["speed"].shape[1])
        self.assertIn(500010011, z["ids"].tolist())
        self.assertNotIn(506800143, z["ids"].tolist(), "ramps are left out, mainline only")
        j = z["ids"].tolist().index(500010011)
        self.assertEqual(float(z["speed"][0, j]), 65.0)
        self.assertEqual(int(z["obs"][0, j]), 100)
        self.assertAlmostEqual(float(z["occ"][0, j]), 0.0014, places=5)
        self.assertEqual(float(z["flow"][0, j]), 1.0)
        self.assertTrue(np.isfinite(z["speed"][:4, j]).all())
        self.assertTrue(np.isnan(z["speed"][4:, j]).all(), "the sample holds the first four steps only")


class Time(unittest.TestCase):
    def test_pacific(self):
        from roadwatch.common import pacific, step_of, time_of
        self.assertEqual(pacific(dt.datetime(2026, 12, 30, 20, 0)), dt.datetime(2026, 12, 30, 12, 0))
        self.assertEqual(pacific(dt.datetime(2026, 7, 1, 20, 0)), dt.datetime(2026, 7, 1, 13, 0))
        self.assertEqual(pacific(dt.datetime(2026, 3, 8, 9, 59)), dt.datetime(2026, 3, 8, 1, 59))
        self.assertEqual(pacific(dt.datetime(2026, 3, 8, 10, 0)), dt.datetime(2026, 3, 8, 3, 0))
        self.assertEqual(pacific(dt.datetime(2026, 11, 1, 9, 0)), dt.datetime(2026, 11, 1, 1, 0))
        t = dt.datetime(2026, 12, 30, 10, 5)
        self.assertEqual(time_of(step_of(t)), t)
        self.assertEqual((step_of(t) // 288 + 6) % 7, t.weekday(), "the weekday of a step: Monday = 0")


if __name__ == "__main__":
    unittest.main()
