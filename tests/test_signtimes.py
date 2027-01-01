"""Travel times on message signs: reading them from real sign messages, the stored changes with the free-flow
minutes, and the match of a logged collision to the stretch between a sign and its destination."""
import datetime as dt
import json
import os
import unittest

from helpers import FIXTURES, TempData
from test_triage import made_up_road


def sample():
    """13 signs as the feed gave them on 2027-01-01 10:42 Pacific (districts 3, 4, 7 and 8)."""
    with open(os.path.join(FIXTURES, "cms_times_sample.json"), encoding="utf-8") as f:
        return f.read()


class Parser(unittest.TestCase):
    def test_real_messages(self):
        from roadwatch import context
        rows = {r["id"]: r for r in context.parse_sign_times(sample())}
        shown = {i: [(t["destination"], t["minutes"], t["via"]) for t in r["times"]] for i, r in rows.items()}
        self.assertEqual(shown, {
            "1266": [("FLORIN", 7, None), ("US 50", 11, None)],                 # under the header "MINUTES TO:"
            "1179": [("ELK GROVE", 11, None), ("US 50", 22, None)],             # " .US 50 22 MIN"
            "5102": [("WATT", 11, None), ("99 / 50", 16, None)],                # a slash inside the destination
            "10": [("OAK ARPT", 10, None), ("OAKLAND", 15, None), ("CASTRO VY", 8, None)],
            "21": [("SJ STATE", 12, None), ("CUPERTINO", 20, None), ("S101 / 85", 17, None)],
            "726726": [("RTE 134", 5, None), ("RTE 118", 25, None)],            # "RTE 134..... 5"
            "805808": [("D ST", 38, None)],
            "800026": [("I-10", 12, "I-215"), ("Devore", 27, "I-215")],         # "VIA I-215 TO"
            "1229": [], "1228": [], "618": [], "800008": []},
            "chain control on two pages, NO TRUCKS / OVER 65 FEET / 19 MILES AHEAD, a blank sign and the two pages "
            "of a slogan show no travel time; the sign out of service is not listed")
        self.assertEqual((rows["1266"]["route"], rows["1266"]["direction"]), (99, "N"))
        self.assertEqual((rows["805808"]["route"], rows["805808"]["direction"]), (15, "S"),
                         'in service is written "True" by districts 3 and 8 and "true" by the others')
        self.assertEqual(sorted(s["id"] for s in context.parse_signs(sample())), [],
                         "none of these is an incident text: the two readings of the feed do not mix")

    def test_lines_written_without_a_gap(self):
        """Lines of district 8 as the feed gave them on 2027-01-01 (signs 800008, 800009, 800016, 800030, 80015)."""
        from roadwatch.context import page_times, time_line
        self.assertEqual([time_line(s) for s in ("CA-21037 MIN", "CA-6021 MIN", "I-1547 MIN", "Devore34 MIN",
                                                 "US-39528 MIN", "15 / 9128 MIN", "60 / 91 12 MIN", "CA-9116 MIN")],
                         [("CA-210", 37), ("CA-60", 21), ("I-15", 47), ("Devore", 34), ("US-395", 28), ("15 / 91", 28),
                          ("60 / 91", 12), ("CA-91", 16)])
        self.assertEqual([time_line(s) for s in ("I-15105 MIN", "CA-62112 MIN", "CA-2109 MIN", "I-15100 MIN",
                                                 "US-395100 MIN", "CA-609 MIN")],
                         [("I-15", 105), ("CA-62", 112), ("CA-210", 9), ("I-15", 100), ("US-395", 100), ("CA-60", 9)],
                         "the digits are cut where a road number ends; route 210 in 9 minutes before route 2 in 109")
        self.assertEqual([t["minutes"] for t in page_times(["I-15100 MIN", "US-395100 MIN"])], [100, 100],
                         "a hundred minutes and more do not lose the page")
        self.assertIsNone(time_line("I-9947 MIN"), "no interstate 99 and none 994: not read")
        self.assertIsNone(time_line("D ST 250 MIN"), "a number that stands apart is not cut into D ST 2 and 50")
        self.assertEqual(page_times(["D ST 250 MIN"]), [])
        self.assertEqual([time_line(s) for s in ("EXPECT 20 MIN", "UP TO 30 MIN", "1 HR 20 MIN", "DELAY 15 MIN")],
                         [None] * 4, "the length of a delay is not a travel time")
        self.assertEqual(page_times(["EXPECT 20 MIN"]), [])
        self.assertIsNone(time_line("WATT 15"), "a bare number counts only under MINUTES TO")
        self.assertEqual(time_line("WATT 15", bare=True), ("WATT", 15))
        self.assertIsNone(time_line("19 MILES AHEAD", bare=True))
        self.assertIsNone(time_line("SPEED LIMIT 300 MIN"), "no travel time is that long")
        self.assertEqual(page_times(["CRASH AHEAD", "EXPECT 20 MIN DELAY"]), [], "a delay is not a travel time")
        self.assertEqual(page_times(["CRASH AHEAD", "DUBLIN 20 MIN"]), [], "one other line: the page is not read")
        self.assertEqual(page_times(["CA-71 10 MIN", "CA-60via15 16 MIN"]),            # sign 800025 of district 8
                         [{"destination": "CA-71", "via": None, "minutes": 10},
                          {"destination": "CA-60via15", "via": "15", "minutes": 16}])

    def test_two_pages(self):
        """No sign showed travel times on one page and other words on the second while the feed was collected;
        this message is put together from two real pages (sign 10 of district 4, sign 800008 of district 8)."""
        from roadwatch import context
        data = json.loads(sample())["data"]
        sign = [x for x in data if x["cms"]["index"] == "10"][0]
        slogan = [x for x in data if x["cms"]["index"] == "800008"][0]["cms"]["message"]
        sign["cms"]["message"]["phase2"] = {k.replace("phase1", "phase2"): v for k, v in slogan["phase1"].items()}
        row = context.parse_sign_times(json.dumps({"data": [sign]}))[0]
        self.assertEqual([t["destination"] for t in row["times"]], ["OAK ARPT", "OAKLAND", "CASTRO VY"],
                         "each page is read on its own")


class Stored(unittest.TestCase):
    def sign(self, *times, ident="129"):
        return {"id": ident, "route": 680, "direction": "N", "lat": 37.6, "lon": -121.9, "name": "CM129",
                "times": [{"destination": d, "via": None, "minutes": m, "line": i + 1} for i, (d, m) in enumerate(times)]}

    def test_one_row_per_change_and_the_free_flow_minutes(self):
        from roadwatch import common, context
        with TempData():
            poll = lambda now, *times, failed=(): context.track_sign_times(
                {} if failed else {4: [self.sign(*times)]}, set(failed), now)
            self.assertEqual(poll("2027-01-04 08:00", ("DUBLIN", 14), ("ANTIOCH", 40)),
                             {"signs": 1, "series": 2, "changes": 2})
            self.assertEqual(poll("2027-01-04 08:04", ("DUBLIN", 14), ("ANTIOCH", 40))["changes"], 0)
            self.assertEqual(poll("2027-01-04 08:08", ("DUBLIN", 19), ("ANTIOCH", 40))["changes"], 1)
            poll("2027-01-04 08:12", failed=[4])                 # no answer from the district: nothing changes
            self.assertEqual(poll("2027-01-04 08:16", ("DUBLIN", 19), ("ANTIOCH", 40))["changes"], 0)
            self.assertEqual(poll("2027-01-04 12:00", ("DUBLIN", 8), ("ANTIOCH", 41))["changes"], 2)
            self.assertEqual(poll("2027-01-04 12:04"), {"signs": 0, "series": 0, "changes": 2},
                             "the sign shows something else: each series ends with a row without minutes")
            rows = list(context.iter_sign_times())
            self.assertEqual([(r["seen"][11:], r["destination"], r["minutes"], r["lowest"]) for r in rows],
                             [("08:00", "DUBLIN", 14, 14), ("08:00", "ANTIOCH", 40, 40), ("08:08", "DUBLIN", 19, 14),
                              ("12:00", "DUBLIN", 8, 8), ("12:00", "ANTIOCH", 41, 40), ("12:04", "DUBLIN", None, 8),
                              ("12:04", "ANTIOCH", None, 40)])
            self.assertEqual({k: rows[4][k] for k in ("sign", "district", "route", "direction", "lat", "lon", "via", "line")},
                             {"sign": "4-129|680N|CM129", "district": 4, "route": 680, "direction": "N", "lat": 37.6,
                              "lon": -121.9, "via": None, "line": 2})
            self.assertEqual(os.listdir(os.path.join(common.DATA, "sign_times")), ["20270104.jsonl"])
            s = context.load_sign_times()["series"]["4-129|680N|CM129|DUBLIN"]
            at = lambda hm: context.minutes_at(s, "2027-01-04 " + hm)
            self.assertEqual([at("07:59"), at("08:00"), at("08:07"), at("08:08"), at("11:59"), at("12:01"), at("12:30")],
                             [None, 14, 14, 19, 19, 8, None], "the value that was up at each minute of the last 4 hours")
            # the next days: the lowest of 14 days; a day that leaves the window takes its low value with it
            poll("2027-01-05 09:00", ("DUBLIN", 12))
            self.assertEqual(context.load_sign_times()["series"]["4-129|680N|CM129|DUBLIN"]["lowest"], 8)
            poll("2027-01-17 09:00", ("DUBLIN", 13))
            self.assertEqual(context.load_sign_times()["series"]["4-129|680N|CM129|DUBLIN"]["lowest"], 8, "day 14 still counts")
            poll("2027-01-18 09:00", ("DUBLIN", 13))
            s = context.load_sign_times()["series"]
            self.assertEqual((s["4-129|680N|CM129|DUBLIN"]["lowest"], sorted(s["4-129|680N|CM129|DUBLIN"]["low"])),
                             (12, ["2027-01-05", "2027-01-17", "2027-01-18"]))
            self.assertEqual([r for r in s["4-129|680N|CM129|DUBLIN"]["recent"] if r[0] < "2027-01-18"], [["2027-01-17 09:00", 13]],
                             "of the older changes only the value that held 4 hours ago is kept")
            self.assertNotIn("4-129|680N|CM129|ANTIOCH", s, "not shown for 14 days: the series is dropped")
            self.assertEqual(len(list(context.iter_sign_times("2027-01-05 00:00"))), 2, "12 then 13: two changes")

    def test_day_files_go_with_the_outcome_arrays(self):
        from roadwatch import collect, common, context
        with TempData():
            day = lambda n: common.fmt(common.now_pacific() - dt.timedelta(days=n))
            for n in (1, 30, 70):
                context.track_sign_times({4: [self.sign(("DUBLIN", 9 + n))]}, set(), day(n))
            self.assertEqual(collect.prune(14, 60), 1)
            self.assertEqual([r["minutes"] for r in context.iter_sign_times()], [39, 10])


class SameIndex(unittest.TestCase):
    """Five signs of district 12 as the feed gave them on 2027-01-01: all carry the index "1". Four show an
    incident text (two of them the same words), one shows rain advice."""

    def rows(self):
        from roadwatch import context
        with open(os.path.join(FIXTURES, "cms_same_index_sample.json"), encoding="utf-8") as f:
            text = f.read()
        return context.parse_signs(text), context.parse_sign_times(text)

    def test_incident_texts_of_signs_that_share_an_index_stay_apart(self):
        from roadwatch import common, context
        with TempData():
            texts, _ = self.rows()
            self.assertEqual(({s["id"] for s in texts}, len(texts)), ({"1"}, 4))
            self.assertEqual(context.track_signs({12: texts}, set(), "2027-01-01 10:40"), 4, "four signs, not one")
            texts, _ = self.rows()
            katella = [s for s in texts if s["name"].startswith("CMS 44")][0]
            katella["message"] = "E-22 FLOOD / AT MAIN ST / LANES OPEN"
            self.assertEqual(context.track_signs({12: texts}, set(), "2027-01-01 10:44"), 4)
            done = common.read_jsonl(context.signs_log_path())
            self.assertEqual([(s["name"][:6], s["since"], s["until"]) for s in done],
                             [("CMS 44", "2027-01-01 10:40", "2027-01-01 10:40")], "one text changed: one span finished")
            now = {s["name"][:6]: s["since"] for s in context.load_signs() if s["until"] == "2027-01-01 10:44"}
            self.assertEqual(now, {"CMS 20": "2027-01-01 10:40", "CMS 40": "2027-01-01 10:40", "CMS 44": "2027-01-01 10:44",
                                   "CMS 89": "2027-01-01 10:40"}, "the other three keep their own start")

    def test_a_row_stored_before_the_signs_were_told_apart_is_carried_on(self):
        """signs_now.json as it was written when the index alone was the key: one row for the whole district."""
        from roadwatch import common, context
        with TempData():
            texts, _ = self.rows()
            old = dict([s for s in texts if s["name"].startswith("CMS 89")][0], since="2027-01-01 09:12",
                       until="2027-01-01 10:36", district=12)
            common.write_json(context.signs_now_path(), {"fetched": "2027-01-01 10:36", "signs": [old]})
            context.track_signs({12: texts}, set(), "2027-01-01 10:40")
            since = {s["name"][:6]: s["since"] for s in context.load_signs()}
            self.assertEqual((since["CMS 89"], since["CMS 20"]), ("2027-01-01 09:12", "2027-01-01 10:40"))
            self.assertEqual(common.read_jsonl(context.signs_log_path()), [], "nothing was finished by the change of key")

    def test_travel_times_of_signs_that_share_an_index_are_separate_series(self):
        from roadwatch import context
        with TempData():
            _, signs = self.rows()
            self.assertEqual([s["times"] for s in signs], [[]] * 5, "none of the five showed a travel time")
            for s in signs[:2]:                                   # the same words on two of them
                s["times"] = [{"destination": "I-405", "via": None, "minutes": 9, "line": 1}]
            self.assertEqual(context.track_sign_times({12: signs}, set(), "2027-01-01 10:40"),
                             {"signs": 2, "series": 2, "changes": 2})
            self.assertEqual(len({s["sign"] for s in context.load_sign_times()["series"].values()}), 2)


class PostmileSense(unittest.TestCase):
    def test_routes_whose_postmiles_grow_west_or_south(self):
        """Route 58 of this table is signed east and west and its postmiles grow westward, as on I-580. Eastbound
        traffic then runs to smaller postmiles: what lies before an eastbound collision lies west of it."""
        import pandas as pd
        from roadwatch import explain, fuse, triage
        west = pd.DataFrame([{"id": 8000 + 100 * (way == "W") + i, "fwy": 58, "dir": way, "abs_pm": 30.0 - i, "lat": 35.0,
                              "lon": -119.0 + i / 56.0} for way in "EW" for i in range(13)])
        S = pd.concat([made_up_road(), west], ignore_index=True)
        self.assertEqual(explain.reversed_routes(S), {(58, "EW")})
        self.assertEqual(explain.reversed_routes(made_up_road()), set())
        road = explain.Road(S)
        at = lambda i: (35.0, -119.0 + i / 56.0)
        x = lambda way, i: triage.position(road, 58, way, *at(i))
        self.assertGreater(x("E", 3), x("E", 8), "eastbound: the point further west is upstream")
        self.assertGreater(x("W", 8), x("W", 3), "westbound: the point further east is upstream")
        cols, u = triage.stretch(road, 58, "E", x("E", 8))
        self.assertEqual(sorted(S.lon.values[cols]), sorted(-119.0 + i / 56.0 for i in range(3, 9)),
                         "the stretch of an eastbound collision: the 5 miles west of it and half a mile east")
        series = lambda i: {"sign": "9-1", "district": 9, "route": 58, "direction": "E", "lat": 35.0,
                            "lon": at(i)[1], "name": "a sign", "destination": "TOWN", "via": None, "line": 1,
                            "lowest": 6, "low": {"2026-12-30": 6}, "recent": [], "until": "2026-12-30 10:00"}
        c = [{"id": "C", "route": 58, "direction": "E", "x": x("E", 8)}]
        self.assertIn("C", fuse.match_sign_times(road, c, [series(5)]), "the sign three miles west of it")
        self.assertEqual(fuse.match_sign_times(road, c, [series(10)]), {}, "the sign east of it: already passed")

    def test_the_station_table(self):
        from roadwatch import explain
        from roadwatch.model import load_stations
        self.assertEqual(explain.reversed_routes(load_stations()), {(71, "NS"), (580, "EW"), (780, "EW")},
                         "SR-70, signed east and west where it runs north, is left as it was")


class Stretch(unittest.TestCase):
    """Route 5 north runs to larger postmiles: a sign at postmile 9 whose lowest minutes are 6 covers the 6.5
    miles after it (65 mph), to postmile 15.5."""

    def setUp(self):
        from roadwatch import fuse, triage
        from roadwatch.explain import Road
        self.fuse, self.triage, self.road = fuse, triage, Road(made_up_road())

    def series(self, way="N", pm=9.0, usual=6, route=5, dest="MAIN ST", sign="7-1", via=None, line=1, days=1):
        on_5 = route == 5
        return {"sign": sign, "district": 7, "route": route, "direction": way, "lat": 34 + pm / 69.0 if on_5 else 36.0,
                "lon": -118.0 if on_5 else -117.0 + pm / 56.0, "name": "a sign", "destination": dest, "via": via,
                "minutes": usual + 3, "lowest": usual, "line": line,
                "low": {f"2026-12-{30 - i}": usual for i in range(days)}, "since": "2026-12-30 10:08",
                "until": "2026-12-30 10:20", "recent": [["2026-12-30 09:00", usual], ["2026-12-30 10:08", usual + 3]]}

    def collision(self, ident="C", way="N", pm=15.0, route=5):
        lat, lon = 34 + pm / 69.0, -118.0
        return {"id": ident, "route": route, "direction": way,
                "x": way and self.triage.position(self.road, route, way, lat, lon)}

    def match(self, series, *collisions):
        return self.fuse.match_sign_times(self.road, list(collisions) or [self.collision()], series)

    def test_direction_upstream_inside_and_outside(self):
        m = self.match([self.series()])["C"]
        self.assertEqual(len(m), 1)
        self.assertAlmostEqual(m[0]["miles_before"], 6.0, delta=0.15)
        self.assertEqual((m[0]["stretch_miles"], m[0]["end_by"], m[0]["series"]["destination"]), (6.5, "minutes", "MAIN ST"))
        self.assertEqual(self.match([self.series(way="S")]), {}, "a sign for the other side of the road")
        self.assertEqual(self.match([self.series()], self.collision(way=None)), {}, "the log names no direction")
        self.assertEqual(self.match([self.series(route=10, way="E")]), {}, "another route")
        self.assertEqual(self.match([self.series(pm=16.0)]), {}, "the sign stands past the collision")
        self.assertEqual(self.match([self.series(usual=5)]), {}, "5 minutes reach 5.4 miles: the collision lies beyond")
        self.assertIn("C", self.match([self.series(pm=15.0)]), "at the sign")
        # southbound traffic runs to smaller postmiles: a sign at postmile 19 covers down to 12.5
        south = self.match([self.series(way="S", pm=19.0)], self.collision("IN", "S", 14.0), self.collision("OUT", "S", 11.0),
                           self.collision("BEHIND", "S", 20.0))
        self.assertEqual(list(south), ["IN"])

    def test_stretch_ends_at_the_junction_when_the_destination_is_a_road_with_stations(self):
        """Route 60 crosses route 5 at postmile 13, four miles past the sign. "CA-60 10 MIN" then covers those four
        miles and not the 10.8 that ten minutes would give."""
        import pandas as pd
        from roadwatch.explain import Road
        cross = pd.DataFrame([{"id": 9000 + i, "fwy": 60, "dir": "E", "abs_pm": 30.0 + i, "lat": 34 + 13 / 69.0,
                               "lon": -118.0 + (i - 3) / 56.0} for i in range(7)])
        self.road = Road(pd.concat([made_up_road(), cross], ignore_index=True))
        near, far = self.collision("NEAR", pm=12.0), self.collision("FAR", pm=15.0)
        m = self.match([self.series(dest="CA-60", usual=10)], near, far)
        self.assertEqual(list(m), ["NEAR"])
        self.assertEqual((m["NEAR"][0]["end_by"], m["NEAR"][0]["stretch_miles"]), ("junction", 4.0))
        m = self.match([self.series(dest="SOMEWHERE", via="CA-60", usual=10)], near, far)
        self.assertEqual((list(m), m["NEAR"][0]["end_by"]), (["NEAR"], "junction"), "reached over route 60: to the junction")
        self.assertEqual(self.match([self.series(dest="SOMEWHERE", via="I-99", usual=10)], near, far), {},
                         "reached over a road that is not found: no stretch")
        m = self.match([self.series(dest="RTE 77", usual=10)], near, far)
        self.assertEqual((sorted(m), m["FAR"][0]["end_by"]), (["FAR", "NEAR"], "minutes"), "no station of route 77")
        m = self.match([self.series(dest="I-5", usual=10)], near, far)
        self.assertEqual(m["FAR"][0]["end_by"], "minutes", "the sign's own road is no junction")
        self.assertEqual(self.match([self.series(dest="CA-60", usual=1)], near), {},
                         "route 60 lies beyond one and a half times the mile of one minute, and so does the collision")

    def test_what_the_page_may_show(self):
        """A stretch by the minutes is shown only with the sign at most 5 miles before the collision and lowest
        minutes that have seen 5 days; a stretch that ends at a junction is shown."""
        shown = lambda s, pm: self.match([s], self.collision(pm=pm))["C"][0]["shown"]
        self.assertFalse(shown(self.series(days=1), 12.0), "3 miles, but the lowest minutes are those of one day")
        self.assertFalse(shown(self.series(days=4), 12.0))
        self.assertTrue(shown(self.series(days=5), 12.0))
        self.assertTrue(shown(self.series(days=5), 13.5), "4.5 miles")
        self.assertFalse(shown(self.series(days=5), 15.0), "6 miles before: kept, not shown")
        import pandas as pd
        from roadwatch.explain import Road
        cross = pd.DataFrame([{"id": 9000 + i, "fwy": 60, "dir": "E", "abs_pm": 30.0 + i, "lat": 34 + 17 / 69.0,
                               "lon": -118.0 + (i - 3) / 56.0} for i in range(7)])
        self.road = Road(pd.concat([made_up_road(), cross], ignore_index=True))
        self.assertTrue(shown(self.series(dest="CA-60", usual=10, days=1), 16.0), "7 miles, to a junction at 8")

    def test_order_the_shown_the_nearest_sign_the_junction_the_first_line(self):
        """A sign with three lines: the third is the nearest place and is often reached over another road; the
        first line is taken."""
        first, third = self.series(usual=30, dest="CITY", line=1), self.series(usual=7, dest="SIDE VY", line=3)
        far = self.series(pm=8.0, usual=12, dest="FAR", sign="7-2")
        m = self.match([far, third, first])["C"]
        self.assertEqual([(x["series"]["sign"], x["series"]["destination"]) for x in m],
                         [("7-1", "CITY"), ("7-1", "SIDE VY"), ("7-2", "FAR")])
        near = self.series(pm=12.0, usual=8, dest="NEAR", sign="7-3", days=5)
        m = self.match([far, third, first, near])["C"]
        self.assertEqual([(x["series"]["destination"], x["shown"]) for x in m],
                         [("NEAR", True), ("CITY", False), ("SIDE VY", False), ("FAR", False)])
        import pandas as pd
        from roadwatch.explain import Road
        cross = pd.DataFrame([{"id": 9000 + i, "fwy": 60, "dir": "E", "abs_pm": 30.0 + i, "lat": 34 + 17 / 69.0,
                               "lon": -118.0 + (i - 3) / 56.0} for i in range(7)])
        self.road = Road(pd.concat([made_up_road(), cross], ignore_index=True))
        m = self.match([first, self.series(usual=10, dest="CA-60", line=2)])["C"]
        self.assertEqual([x["series"]["destination"] for x in m], ["CA-60", "CITY"], "on one sign the junction first")

    def test_minutes_at_the_log_and_ten_minutes_later(self):
        m = self.match([self.series()])["C"][0]
        v = self.fuse.sign_time_at(m, "2026-12-30 10:02", "2026-12-30 10:12")
        self.assertEqual({k: v[k] for k in ("sign", "destination", "line", "minutes", "minutes_at_log", "lowest",
                                            "lowest_days", "end_by", "shown")},
                         {"sign": "7-1", "destination": "MAIN ST", "line": 1, "minutes": 9, "minutes_at_log": 6,
                          "lowest": 6, "lowest_days": 1, "end_by": "minutes", "shown": False})
        self.assertIsNone(self.fuse.sign_time_at(m, "2026-12-30 10:02", "2026-12-30 10:45")["minutes"],
                          "last read 25 minutes before: what the sign shows now is not known")


if __name__ == "__main__":
    unittest.main()
