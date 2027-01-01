"""Delay now at a logged collision: the computation on a small made-up road, the order of the fused list, the row
stored 10 minutes after the log, the retention of what the outcome is computed from, the coded log lines."""
import datetime as dt
import os
import unittest

import numpy as np
import pandas as pd

from helpers import TempData

G0 = 1_000_000                                   # first global step of the made-up arrays
LOSS = 100 * (1 / 30 - 1 / 60)                   # 100 vehicles at 30 mph where 60 is usual: vehicle-hours per mile


def made_up_road():
    """Route 5, both directions, one station per mile from postmile 8 to 20, on a meridian (69 miles per degree,
    near enough). Northbound traffic runs to larger postmiles, so upstream of a northbound collision is south.
    Route 10 the same way on a parallel, far from it: eastbound traffic runs to larger postmiles."""
    rows = [{"id": 1000 * (way == "S") + pm, "fwy": 5, "dir": way, "abs_pm": float(pm), "lat": 34 + pm / 69.0,
             "lon": -118.0} for way in "NS" for pm in range(8, 21)]
    rows += [{"id": 5000 + 1000 * (way == "W") + pm, "fwy": 10, "dir": way, "abs_pm": float(pm), "lat": 36.0,
              "lon": -117.0 + pm / 56.0} for way in "EW" for pm in range(8, 21)]
    return pd.DataFrame(rows)


def arrays(S, steps=6):
    n = len(S)
    return {"speed": np.full((steps, n), 60.0, np.float32), "flow": np.full((steps, n), 100.0, np.float32),
            "usual": np.full((steps, n), 60.0, np.float32), "obs": np.full((steps, n), 100, np.uint8)}


def logged(step, minute=2):
    from roadwatch.common import fmt, time_of
    return fmt(time_of(step) + dt.timedelta(minutes=minute))


class Delay(unittest.TestCase):
    def setUp(self):
        from roadwatch import triage
        from roadwatch.explain import Road
        self.triage = triage
        self.S = made_up_road()
        self.road = Road(self.S)
        self.col = {(r.dir, int(r.abs_pm)): i for i, r in self.S.iterrows()}

    def measure(self, A, incidents, newest=G0 + 3):
        return self.triage.measure(self.road, A["speed"], A["flow"], A["usual"], A["obs"], G0, newest, incidents)

    def collision(self, ident, way, pm, step=G0 + 1):
        if way in "EW":
            return {"id": ident, "logged": logged(step), "route": 10, "direction": way, "lat": 36.0,
                    "lon": -117.0 + pm / 56.0}
        return {"id": ident, "logged": logged(step), "route": 5, "direction": way, "lat": 34 + pm / 69.0, "lon": -118.0}

    def test_east_and_west(self):
        """Eastbound traffic runs to larger postmiles like northbound: upstream of an eastbound collision is west."""
        A = arrays(self.S)
        for way in "EW":
            A["speed"][:, self.col[way, 13]] = 30.0            # 2.2 miles west of the collision, on both sides
            A["speed"][:, self.col[way, 17]] = 20.0            # 1.8 miles east of it
        m = self.measure(A, [self.collision("E", "E", 15.2), self.collision("W", "W", 15.2)])
        self.assertAlmostEqual(m["E"]["x"], -15.2, places=2)
        self.assertAlmostEqual(m["W"]["x"], 15.2, places=2)
        self.assertAlmostEqual(m["E"]["now"]["delay_vh"], LOSS * 1.0, places=2, msg="eastbound: the queue to the west")
        self.assertAlmostEqual(m["W"]["now"]["delay_vh"], 100 * (1 / 20 - 1 / 60) * 1.0, places=2,
                               msg="westbound: the queue to the east")
        self.assertEqual((m["E"]["now"]["sharing"], m["W"]["now"]["sharing"]), (1, 1), "two sides, two roads")

    def test_station_without_a_usual_speed(self):
        A = arrays(self.S)
        A["speed"][:, self.col["N", 14]] = 30.0
        A["speed"][:, self.col["N", 13]] = 5.0                 # stopped, but nothing says what is usual there
        A["usual"][:, self.col["N", 13]] = np.nan
        now = self.measure(A, [self.collision("A", "N", 15.2)])["A"]["now"]
        self.assertAlmostEqual(now["delay_vh"], LOSS * 1.0, places=2, msg="no usual speed: no delay is claimed there")
        self.assertEqual((now["stations_used"], now["covered_miles"]), (5, 5.5), "the station still measures and covers")
        A["usual"][:, self.col["N", 13]] = 0.0
        self.assertAlmostEqual(self.measure(A, [self.collision("A", "N", 15.2)])["A"]["now"]["delay_vh"], LOSS, places=2)

    def test_stretch_direction_and_stations_that_do_not_measure(self):
        A = arrays(self.S)
        for pm in (13, 14):
            A["speed"][:, self.col["N", pm]] = 30.0            # the queue: 1.2 and 2.2 miles upstream
        A["speed"][:, self.col["N", 16]] = 10.0                # 0.8 mile downstream: outside the stretch
        A["speed"][:, self.col["N", 9]] = 10.0                 # 6.2 miles upstream: outside the stretch
        A["speed"][:, [self.col["S", pm] for pm in range(8, 21)]] = 10.0     # the other side of the road
        A["speed"][:, self.col["N", 12]] = 5.0                 # stopped, but the station is not measuring
        A["obs"][:, self.col["N", 12]] = 0
        m = self.measure(A, [self.collision("A", "N", 15.2)])["A"]
        self.assertAlmostEqual(m["x"], -15.2, places=2, msg="the postmile between stations 15 and 16, growing upstream")
        now = m["now"]
        # measuring stations at 0.2, 1.2, 2.2 and 4.2 miles upstream cover 1.2, 1.0, 1.5 and 1.8 miles
        self.assertEqual((now["stations_used"], now["covered_miles"]), (4, 5.5))
        self.assertAlmostEqual(now["delay_vh"], LOSS * (1.0 + 1.5), places=2)
        self.assertEqual(now["step"], G0 + 3, "the newest known step")
        self.assertAlmostEqual(m["since_log"], 3 * LOSS * 2.5, places=1, msg="three known steps since the logged minute")
        self.assertAlmostEqual(m["decision"]["delay_vh"], LOSS * 2.5, places=2)
        self.assertEqual(m["decision"]["step"], G0 + 1, "10 minutes after the log: the step of the logged minute")
        # the same place on the southbound side: its upstream is north, where every station stands at 10 mph
        s = self.measure(A, [self.collision("B", "S", 15.2)])["B"]
        self.assertAlmostEqual(s["x"], 15.2, places=2)
        self.assertAlmostEqual(s["now"]["delay_vh"], 100 * (1 / 10 - 1 / 60) * 5.5, places=1)

    def test_faster_than_usual_counts_nothing_and_speed_floor(self):
        A = arrays(self.S)
        A["speed"][:] = 70.0
        A["speed"][:, self.col["N", 14]] = 1.0                 # counted as 5 mph
        m = self.measure(A, [self.collision("A", "N", 15.2)])["A"]
        self.assertAlmostEqual(m["now"]["delay_vh"], 100 * (1 / 5 - 1 / 60) * 1.0, places=1)

    def test_equal_share_beside_the_whole_and_entries_of_one_collision_count_once(self):
        A = arrays(self.S)
        for pm in (13, 14):
            A["speed"][:, self.col["N", pm]] = 30.0
        both = [self.collision("A", "N", 15.2), self.collision("B", "N", 12.9),
                {**self.collision("A2", "N", 15.0), "logged": logged(G0 + 1, 4)}]     # the same collision, called in twice
        m = self.measure(A, both)
        self.assertEqual((m["A"]["merged_into"], m["A2"]["merged_into"], m["B"]["merged_into"]), (None, "A", None))
        a, b = m["A"]["now"], m["B"]["now"]
        # station 14 lies on A's stretch only; station 13 (0.1 mile downstream of B) on both
        self.assertAlmostEqual(a["delay_vh"], LOSS * 2.0, places=2, msg="the whole stretch: what the list is ranked by")
        self.assertAlmostEqual(a["delay_split_vh"], LOSS * (1.0 + 1.0 / 2), places=2)
        self.assertEqual((a["sharing"], b["sharing"]), (2, 2))
        self.assertAlmostEqual(b["delay_split_vh"], b["delay_vh"] / 2, places=2)
        self.assertAlmostEqual(m["A2"]["now"]["delay_split_vh"], LOSS * (1.0 + 1.0 / 2), places=1,
                               msg="the second entry of one collision does not take a share of its own")

    def test_no_sensors_no_number(self):
        T = self.triage
        A = arrays(self.S)
        A["obs"][:, [self.col["N", pm] for pm in (13, 14, 15)]] = 0            # nothing near the scene measures
        m = self.measure(A, [self.collision("A", "N", 15.2)])["A"]
        self.assertEqual((m["now"], m["status"], m["decision"]), (None, T.NO_SENSOR, None))
        A = arrays(self.S)
        A["obs"][:, [self.col["N", pm] for pm in (11, 12, 13, 14)]] = 0        # one station: 1.7 of 5.5 miles
        self.assertIsNone(self.measure(A, [self.collision("A", "N", 15.2)])["A"]["now"])
        A = arrays(self.S)
        A["flow"][:, :] = np.nan                                               # speed without flow is no measurement
        self.assertIsNone(self.measure(A, [self.collision("A", "N", 15.2)])["A"]["now"])
        A = arrays(self.S)
        m = self.measure(A, [self.collision("A", "N", 15.2), self.collision("W", "N", 15.2, G0 + 5),
                             {**self.collision("D", "N", 15.2), "direction": None},
                             self.collision("F", "N", 40.0)], newest=G0 + 3)
        self.assertEqual(m["A"]["now"]["delay_vh"], 0.0, "measured, and nothing is lost: a number, not a gap")
        self.assertEqual((m["W"]["status"], m["D"]["status"], m["F"]["status"]), (T.WAITING, T.NO_ROAD, T.NO_ROAD))
        old = self.measure(arrays(self.S, 45), [self.collision("A", "N", 15.2)], newest=G0 + 40)["A"]
        self.assertEqual((old["now"], old["status"]), (None, T.CLOSED), "3 hours after the log the collision is not ranked")
        self.assertIsNotNone(old["decision"])


class FusedList(unittest.TestCase):
    """The real station table: three logged collisions on one road, far apart; one has no measuring station."""

    def setUp(self):
        from roadwatch import common, detect, triage
        from roadwatch.collect import incident_row
        from roadwatch.explain import Road
        self.tmp = TempData()
        self.tmp.__enter__()
        self.addCleanup(self.tmp.__exit__)
        det = self.det = detect.Detector(download=False)
        S = det.S
        road = Road(S)
        cols = max((c for k, c in road.chain.items() if (S.district.values[c] == 4).all()), key=len)[::-1]
        x = -road.s[cols] / triage.KM_PER_MILE
        spots, at = [], x[0] + 1
        for k in range(len(cols)):                               # spots at least 12 miles apart, going upstream
            if x[k] >= at and ((x > x[k]) & (x <= x[k] + 5)).sum() >= 5 and len(spots) < 3:
                spots.append(k)
                at = x[k] + 12
        self.assertEqual(len(spots), 3, "the longest road of district 4 holds three such spots")
        day = common.day_of(dt.date(2026, 12, 30))
        self.newest = day * common.DAY + 149                     # the step 12:25 to 12:30
        det.day("obs", day)[96:150, cols] = 100
        det.day("speed", day)[96:150, cols] = 62.0
        det.day("flow", day)[96:150, cols] = 100.0
        det._usual[day] = {"speed": np.full((common.DAY, len(S)), 60.0, np.float32)}
        up = lambda k, miles: cols[(x > x[k]) & (x <= x[k] + miles)]
        det.day("speed", day)[130:150, up(spots[0], 2)] = 45.0   # a little delay, from 10:50
        det.day("speed", day)[130:150, up(spots[1], 5)] = 12.0   # a long queue
        self.day, self.blind = day, cols[(x >= x[spots[2]] - 3) & (x <= x[spots[2]] + 6)]
        det.day("obs", day)[96:150, self.blind] = 0
        s = [S.iloc[int(cols[k])] for k in spots]
        self.before_blind = S.iloc[int(up(spots[2], 5)[0])]      # the next station upstream of the third spot
        self.way = s[0]["dir"]
        self.row = row = lambda i, k, t, way=True: incident_row(
            i, "1183-Trfc Collision-Unkn Inj", t, float(s[k].lat), float(s[k].lon),
            f"I{int(s[k].fwy)} {s[k]['dir']} / Somewhere" if way else f"I{int(s[k].fwy)} / Somewhere", t)
        self.incidents = [row("SMALL", 0, "2026-12-30 12:02"), row("BIG", 1, "2026-12-30 11:47"),
                          row("BLIND", 2, "2026-12-30 12:10"), row("FRESH", 1, "2026-12-30 12:27")]
        common.write_json(det.state_path, {"last_scored": {"4": self.newest}})

    def test_sorted_by_delay_now_with_the_unranked_last(self):
        from roadwatch import fuse
        ev = fuse.build(self.det, self.incidents, [], None, [], self.newest)
        self.assertEqual([e["id"] for e in ev], ["FRESH", "BIG", "SMALL", "BLIND"],
                         "largest delay first; two collisions in one queue both carry it, the newer one first")
        fresh, big, small, blind = ev
        self.assertEqual([e["rank"] for e in ev], [1, 2, 3, None])
        self.assertEqual((big["delay_now_vh"], big["sharing"]), (fresh["delay_now_vh"], 2))
        self.assertAlmostEqual(big["delay_now_split_vh"] + fresh["delay_now_split_vh"], big["delay_now_vh"], places=1)
        self.assertEqual([e["id"] for e in sorted(ev[:3], key=lambda e: -e["delay_now_vh"])], [e["id"] for e in ev[:3]],
                         "the rank follows the delay of the whole stretch, not the share")
        self.assertGreater(fresh["delay_now_vh"], small["delay_now_vh"])
        self.assertGreater(small["delay_now_vh"], 0)
        self.assertGreaterEqual(big["stations_used"], 5)
        self.assertEqual((blind["delay_now_vh"], blind["delay_status"], blind["severity"], blind["stations_used"]),
                         (None, "no working sensor", "no working sensor", 0))
        self.assertEqual((big["age_min"], big["direction_inferred"]), (43, False))
        self.assertEqual(big["same_collision_as"], None)
        self.assertEqual(fresh["same_collision_as"], None, "40 minutes apart: another collision in the same queue")

    def test_blocking_first_only_where_no_sensor_works(self):
        """Blocking reported in the first 5 minutes is a second key inside "no working sensor", for 3 hours; the
        order by delay of the collisions with sensors does not move."""
        from roadwatch import fuse
        block = lambda hm: {"blocking": {"time": "2026-12-30 " + hm, "seen": "2026-12-30 " + hm}}
        incidents = self.incidents + [self.row("BLIND-B", 2, "2026-12-30 11:50"), self.row("BLIND-LATE", 2, "2026-12-30 12:00"),
                                      self.row("BLIND-NEW", 2, "2026-12-30 12:20"), self.row("BLIND-OLD", 2, "2026-12-30 08:40"),
                                      self.row("WAIT-B", 0, "2026-12-30 12:38"), self.row("WAIT-NEW", 0, "2026-12-30 12:41")]
        flags = {"SMALL": block("12:03"), "BLIND-B": block("11:55"), "BLIND-LATE": block("12:06"), "BLIND-OLD": block("08:41"),
                 "WAIT-B": block("12:39")}
        ev = fuse.build(self.det, incidents, [], None, [], self.newest, flags=flags)
        self.assertEqual([e["id"] for e in ev], ["FRESH", "BIG", "SMALL", "BLIND-B", "BLIND-NEW", "BLIND", "BLIND-LATE", "BLIND-OLD",
                                                 "WAIT-NEW", "WAIT-B"],
                         "ranked by delay as before; then blocking in the first 5 minutes, then newest first; in another "
                         "class without a rank (waiting for data) the marker moves nothing")
        by = {e["id"]: e for e in ev}
        self.assertEqual([e["rank"] for e in ev], [1, 2, 3] + [None] * 7)
        self.assertEqual([i for i in by if by[i]["blocking_5min"]], ["SMALL", "BLIND-B", "BLIND-OLD", "WAIT-B"],
                         "6 minutes after the log is not the first 5; the old one has the marker but not the place")
        self.assertEqual({by[i]["severity"] for i in by if i.startswith("BLIND")}, {"no working sensor"})
        self.assertEqual({by[i]["severity"] for i in by if i.startswith("WAIT")}, {"waiting for data"})
        self.assertGreater(by["BLIND-OLD"]["age_min"], fuse.RANKED_MINUTES)

    def test_log_state_road_state_and_sign_on_the_row(self):
        from roadwatch import common, fuse
        at = lambda hm: dt.datetime.strptime("2026-12-30 " + hm, "%Y-%m-%d %H:%M")
        b = self.before_blind
        sign = {"id": "7", "route": int(b.fwy), "direction": b["dir"], "lat": float(b.lat), "lon": float(b.lon),
                "name": "a sign", "message": "CRASH AHEAD / 2 RIGHT LNS BLKD", "since": "2026-12-30 12:22",
                "until": "2026-12-30 12:30", "district": 4}
        log_state = {"fetched": "2026-12-30 12:29", "open": {"BIG": {"type": "1179-Trfc Collision-1141 Enrt"}},
                     "closed": {"SMALL": {"id": "SMALL", "last_seen": "2026-12-30 12:21", "gone": "2026-12-30 12:25",
                                          "type": "1182-Trfc Collision-No Inj"}}}
        out = fuse.update(self.det, self.incidents, [], None, [], now=at("12:31"), signs=[sign], log_state=log_state)
        by = {e["id"]: e for e in out["events"]}
        self.assertEqual(by["BIG"]["log"], {"open": True, "last_seen": "2026-12-30 12:29", "type": "1179-Trfc Collision-1141 Enrt"})
        self.assertEqual((by["SMALL"]["log"]["open"], by["SMALL"]["log"]["last_seen"]), (False, "2026-12-30 12:21"))
        self.assertIsNone(by["BLIND"]["log"], "nothing is known of an entry that was never seen open or closing")
        self.assertEqual((by["BIG"]["road_state"]["state"], by["BIG"]["road_state"]["slow_from"]),
                         ("still slow", "2026-12-30 11:45"), "slow from the step that holds the logged minute")
        self.assertEqual(by["SMALL"]["road_state"]["state"], "still slow", "the loops, whatever the log: the entry has closed")
        self.assertIsNone(by["BLIND"]["road_state"], "no working sensor: no state is claimed")
        self.assertEqual([i for i in by if by[i]["sign"]], ["BLIND"])
        s = by["BLIND"]["sign"]
        self.assertEqual((s["message"], s["minutes_after_log"], s["lanes"], s["up"]),
                         ("CRASH AHEAD / 2 RIGHT LNS BLKD", 12, True, True))
        self.assertTrue(0 < s["km_upstream"] <= 10)
        self.assertEqual(set(common.read_json(fuse.fused_path())["notes"]), {"road_state", "sign", "blocking", "sign_time"})
        row = [r for r in common.read_jsonl(fuse.triage_path()) if r["id"] == "BLIND"][0]
        self.assertEqual((row["sign_since"], row["blocking_5min"], row["flags"]), ("2026-12-30 12:22", False, None))
        self.det.day("speed", self.day)[147:150, :] = 62.0         # 12:15 to 12:30: nothing slow any more
        fuse._stored["path"] = None
        late = fuse.update(self.det, self.incidents, [], None, [], now=at("12:50"), signs=[sign], log_state=log_state)
        by = {e["id"]: e for e in late["events"]}
        self.assertEqual(by["BIG"]["road_state"], {"state": "flowing again", "slow_from": "2026-12-30 11:45",
                                                   "slow_to": "2026-12-30 12:15", "slow_to_minutes_after_log": 28})
        self.assertIsNone(by["BIG"]["log"]["open"], "the feed was last read 21 minutes ago: open or not is not known")
        self.assertFalse(by["BLIND"]["sign"]["up"], "last seen 20 minutes ago")

    def test_sign_travel_time_beside_the_row_and_in_the_stored_row(self):
        """A sign before the collision without sensors and one before a collision with sensors: both get the
        minutes in the list and in the row stored at log + 10; the order of the list does not move."""
        from roadwatch import common, fuse
        at = lambda hm: dt.datetime.strptime("2026-12-30 " + hm, "%Y-%m-%d %H:%M")
        S = self.det.S
        small = self.incidents[0]
        i = int(np.argmin(np.where((S.fwy.values == small["route"]) & (S["dir"].values == small["direction"]),
                                   (S.lat.values - small["lat"]) ** 2 + (S.lon.values - small["lon"]) ** 2, np.inf)))
        days = lambda n: {f"2026-12-{30 - k}": 9 + (k == 0) for k in range(n)}
        series = lambda key, st, dest, recent, low: {
            "sign": key, "district": 4, "route": int(st.fwy), "direction": st["dir"], "lat": float(st.lat),
            "lon": float(st.lon), "name": "sign " + key, "destination": dest, "via": None, "minutes": recent[-1][1],
            "lowest": 9, "line": 1, "low": low, "since": recent[-1][0], "until": "2026-12-30 12:30",
            "recent": recent}
        sign_times = {"fetched": "2026-12-30 12:30", "series": {
            "a": series("4-1", self.before_blind, "HERE", [["2026-12-30 09:00", 10], ["2026-12-30 12:14", 12],
                                                           ["2026-12-30 12:26", 15]], days(5)),
            "b": series("4-2", S.iloc[i], "THERE", [["2026-12-30 09:00", 11]], days(2))}}
        plain = fuse.update(self.det, self.incidents, [], None, [], now=at("12:31"))
        fuse._stored["path"] = None
        os.remove(fuse.triage_path())
        out = fuse.update(self.det, self.incidents, [], None, [], now=at("12:31"), sign_times=sign_times)
        self.assertEqual([(e["id"], e["rank"], e["severity"]) for e in out["events"]],
                         [(e["id"], e["rank"], e["severity"]) for e in plain["events"]], "no rank and no class from it")
        by = {e["id"]: e for e in out["events"]}
        self.assertEqual({k: by["BLIND"]["sign_time"][k] for k in ("sign", "name", "destination", "minutes", "lowest",
                                                                   "lowest_days", "minutes_at_log", "change_since_log",
                                                                   "since", "stretch_miles", "end_by", "shown")},
                         {"sign": "4-1", "name": "sign 4-1", "destination": "HERE", "minutes": 15, "lowest": 9,
                          "lowest_days": 5, "minutes_at_log": 10, "change_since_log": 5, "since": "2026-12-30 12:26",
                          "stretch_miles": 9.8, "end_by": "minutes", "shown": True})
        self.assertTrue(0 <= by["BLIND"]["sign_time"]["miles_before"] <= 5)
        small = by["SMALL"]["sign_time"]
        self.assertEqual((small["minutes"], small["change_since_log"], small["shown"], by["SMALL"]["rank"] is not None),
                         (11, 0, False, True), "kept in the list where loops measure too; two days seen: not for the page")
        self.assertIsNone(by["BIG"]["sign_time"])
        rows = {r["id"]: r for r in common.read_jsonl(fuse.triage_path())}
        self.assertEqual(rows["BLIND"]["sign_times"], [
            {"sign": "4-1", "destination": "HERE", "via": None, "line": 1, "minutes": 12, "minutes_at_log": 10,
             "lowest": 9, "lowest_days": 5, "miles_before": by["BLIND"]["sign_time"]["miles_before"],
             "stretch_miles": 9.8, "end_by": "minutes", "shown": True}],
            "logged 12:10: what the sign showed at 12:20, not the 15 of 12:26")
        self.assertEqual([(t["sign"], t["minutes"], t["lowest"], t["lowest_days"], t["shown"])
                          for t in rows["SMALL"]["sign_times"]], [("4-2", 11, 9, 2, False)],
                         "the stored rows are broader than the page")
        self.assertIsNotNone(rows["SMALL"]["delay_vh"], "with loops: the row holds both, for the later test")
        self.assertEqual(rows["BIG"]["sign_times"], [])
        late = fuse.update(self.det, self.incidents, [], None, [], now=at("12:45"), sign_times=sign_times)
        self.assertIsNone({e["id"]: e for e in late["events"]}["BLIND"]["sign_time"],
                          "the sign was last read 15 minutes ago: nothing is shown")

    def test_share_of_stations_measuring_per_district(self):
        """The setup lets one road of district 4 measure, less a blind stretch; district 7 has files and no loop."""
        from roadwatch import common
        S, obs = self.det.S, self.det.day("obs", self.day)
        n4 = int((S.district.values == 4).sum())
        on = int((obs[149] == 100).sum())
        self.assertGreater(on, 20)
        name = lambda d, row: f"D{d:02d}_{common.time_of(self.day * common.DAY + row):%Y%m%d%H%M%S}.gz"
        files = [name(d, row) for d in (4, 7) for row in range(140, 150)]
        measuring = lambda: self.det.measuring({"4": self.newest}, files)["4"]
        m = self.det.measuring({"4": self.newest, "7": self.newest}, files)
        self.assertEqual(m["4"], {"step": "2026-12-30 12:25", "stations": n4, "measuring": on, "share": round(on / n4, 3),
                                  "outage": False})
        self.assertEqual((m["7"]["measuring"], m["7"]["share"], m["7"]["stations"] > 1000, m["7"]["outage"]),
                         (0, 0.0, True, True), "the district has a newest step and none of its stations measures")
        obs[149, np.nonzero(obs[149] == 100)[0][:3]] = 30          # three stations report a third of their samples
        self.assertEqual(measuring()["measuring"], on - 3, "observed, but under 50%: not measuring")
        obs[148:150] = 0
        m = measuring()
        self.assertEqual((m["measuring"], m["share"], m["outage"]), (0, 0.0, False), "two steps at 0 are not an outage")
        obs[147] = 0
        self.assertTrue(measuring()["outage"], "three in a row are")
        files.remove(name(4, 147))                                # the file of 12:15 never came: its row is empty
        self.assertFalse(measuring()["outage"], "the three latest steps with a file: 12:10 measured")
        obs[146] = 0
        self.assertTrue(measuring()["outage"])
        del files[:]
        self.assertFalse(measuring()["outage"], "no file is known: nothing is said")

    def test_page_request_holds_every_rank(self):
        """The sensor data runs behind the clock: a collision can still be ranked when the clock says it was
        logged more than 3 hours ago. The page asks for 180 minutes and gets ranks 1, 2, 3 ... without a gap."""
        from roadwatch import fuse, server
        at = lambda hm: dt.datetime.strptime("2026-12-30 " + hm, "%Y-%m-%d %H:%M")
        incidents = self.incidents + [self.row("EARLY", 0, "2026-12-30 09:37")]
        fuse.update(self.det, incidents, [], None, [], now=at("12:31"))
        old = server.now_pacific
        server.now_pacific = lambda: at("12:40")
        try:
            app = server.App()
            page = app.fused(fuse.RANKED_MINUTES)["events"]
            hour = app.fused(60)["events"]
        finally:
            server.now_pacific = old
        ranks = [e["rank"] for e in page if e["rank"]]
        self.assertEqual(ranks, [1, 2, 3, 4])
        self.assertEqual([e["rank"] for e in page], ranks + [None], "the ranked ones first, then the one without a number")
        early = [e for e in page if e["id"] == "EARLY"][0]
        self.assertEqual((early["age_min"] > 180, early["rank"] is not None), (True, True))
        self.assertEqual(sorted(e["id"] for e in hour), ["BIG", "BLIND", "FRESH", "SMALL"],
                         "a shorter request holds what was logged in that time, with the ranks of the whole list")

    def test_direction_inferred_when_the_log_names_none(self):
        from roadwatch import common, fuse
        incidents = [self.row("NOWAY", 1, "2026-12-30 12:05", way=False)]
        out = fuse.update(self.det, incidents, [], None, [], now=dt.datetime(2026, 12, 30, 12, 31))
        e = out["events"][0]
        self.assertEqual((e["direction"], e["measured_direction"], e["direction_inferred"]), (None, self.way, True),
                         "the side with the worse impact")
        self.assertEqual(e["rank"], 1)
        self.assertGreater(e["delay_now_vh"], 0)
        row = common.read_jsonl(fuse.triage_path())[0]
        self.assertEqual((row["direction"], row["direction_inferred"]), (self.way, True), "the stored row says so")

    def test_stored_row_names_the_true_reason(self):
        """Stations that measure now but did not at the logged minute: no working sensor, not a wait for data."""
        from roadwatch import common, fuse
        self.det.day("obs", self.day)[146:150, self.blind] = 100              # they measure from 12:10 on
        out = fuse.update(self.det, [self.row("DARK", 2, "2026-12-30 11:52")], [], None, [],
                          now=dt.datetime(2026, 12, 30, 12, 31))
        self.assertEqual(out["events"][0]["severity"], "no measurable effect")
        row = common.read_jsonl(fuse.triage_path())[0]
        self.assertEqual((row["severity"], row["delay_vh"], row["sensor_step"]), ("no working sensor", None, None))

    def test_row_at_ten_minutes_is_written_once(self):
        from roadwatch import common, fuse
        at = lambda hm: dt.datetime.strptime("2026-12-30 " + hm, "%Y-%m-%d %H:%M")
        out = fuse.update(self.det, self.incidents, [], None, [], now=at("12:31"))
        rows = common.read_jsonl(fuse.triage_path())
        self.assertEqual((out["stored"], sorted(r["id"] for r in rows)), (3, ["BIG", "BLIND", "SMALL"]),
                         "FRESH was logged 4 minutes ago: its row waits")
        by = {r["id"]: r for r in rows}
        self.assertEqual((by["BIG"]["logged"], by["BIG"]["sensor_step"], by["BIG"]["written"]),
                         ("2026-12-30 11:47", "2026-12-30 11:45", "2026-12-30 12:31"))
        self.assertGreater(by["BIG"]["delay_vh"], by["SMALL"]["delay_vh"])
        self.assertEqual((by["BIG"]["severity"], by["BIG"]["route"], by["BIG"]["direction_inferred"]),
                         ("blocked", self.incidents[1]["route"], False))
        self.assertEqual((by["BLIND"]["delay_vh"], by["BLIND"]["severity"], by["BLIND"]["stations_used"]),
                         (None, "no working sensor", 0))
        self.assertFalse([k for e in out["events"] for k in e if k.startswith("_")], "no working value in fused.json")
        self.assertEqual(common.read_json(fuse.fused_path())["events"][0]["id"], "FRESH")
        self.assertEqual(fuse.update(self.det, self.incidents, [], None, [], now=at("12:34"))["stored"], 0)
        fuse._stored["path"] = None                               # a restart: the ids are read from the file
        self.assertEqual(fuse.update(self.det, self.incidents, [], None, [], now=at("12:38"))["stored"], 1)
        rows = common.read_jsonl(fuse.triage_path())
        self.assertEqual(sorted(r["id"] for r in rows), ["BIG", "BLIND", "FRESH", "SMALL"])
        self.assertEqual((rows[-1]["id"], rows[-1]["sensor_step"]), ("FRESH", "2026-12-30 12:25"))


class Retention(unittest.TestCase):
    def test_outcome_arrays_are_kept_longer(self):
        from roadwatch import collect, common
        with TempData() as tmp:
            stamp = lambda days: (common.now_pacific() - dt.timedelta(days=days)).strftime("%Y%m%d")
            names = []
            for days in (10, 20, 70):
                d = stamp(days)
                names += [("live", f"D04_{d}120000.gz"), ("profile", f"usual_{d}.npz"), ("profile", f"recur_{d}.npy"),
                          ("profile", f"recur_{d}.npy.json")]
                names += [("state", f"{k}_{d}.npy") for k in ("speed", "flow", "occ", "obs", "score")]
            for folder, name in names:
                os.makedirs(os.path.join(tmp, folder), exist_ok=True)
                open(os.path.join(tmp, folder, name), "w").close()
            with open(os.path.join(tmp, "state", "state.json"), "w") as f:
                f.write("{}")
            self.assertEqual(collect.prune(14, 60), 4 + 9)
            left = {n for folder in ("live", "state", "profile") for n in os.listdir(os.path.join(tmp, folder))}
            d10, d20, d70 = stamp(10), stamp(20), stamp(70)
            self.assertEqual(left, {n for _, n in names if d10 in n} | {"state.json"} |
                             {f"{k}_{d20}.npy" for k in ("speed", "flow", "occ", "obs")} | {f"usual_{d20}.npz"})
            self.assertFalse([n for n in left if d70 in n])
            old = os.environ.get("ROADWATCH_CONFIG")
            os.environ["ROADWATCH_CONFIG"] = os.path.join(tmp, "config.json")
            try:
                self.assertEqual(common.retention(), {"raw_days": 14, "outcome_days": 60}, "no config file")
                common.write_json(os.environ["ROADWATCH_CONFIG"], {"retention": {"outcome_days": 15}})
                self.assertEqual(common.retention(), {"raw_days": 14, "outcome_days": 15})
                self.assertEqual(collect.prune(), 5, "the retention of the config file: day 20 goes too")
            finally:
                if old is None:
                    del os.environ["ROADWATCH_CONFIG"]
                else:
                    os.environ["ROADWATCH_CONFIG"] = old


KML = """<Placemark><description><![CDATA[<div>CHP Incident 261231XX0001</div>
<h2 class="iw-title">1183-Trfc Collision-Unkn Inj</h2>
<p class="iw-text">Dec 31 2026  1:27PM <br> I80 W / Example St Ofr</p>
<p class="iw-text">Dec 31 2026  1:43PM [9] [Notification] [CHP]-Problem changed from 1183-Trfc Collision-Unkn Inj to 1179-Trfc Collision-1141 Enrt by CHP [Shared]<br />Dec 31 2026  1:40PM [8] LNS OPEN<br />Dec 31 2026  1:36PM [7] NEG 1141 // 1185 ENRT<br />Dec 31 2026  1:33PM [5] H30 O/H # 1-3 BLOCKED [Shared]<br />Dec 31 2026  1:32PM [4] SEMI ON ITS SIDE BLOCKING ALL LNS<br />Dec 31 2026  1:29PM [3] BLKG LN 1 AND 2<br />Dec 31 2026  1:29PM [2] GRN EXAMPLE SD VS WHI EXAMPLE PK 7ABC123<br /></p>]]></description>
<Point><coordinates>-122.3,37.8,0</coordinates></Point></Placemark>"""


class LogLines(unittest.TestCase):
    def test_codes_are_kept_and_the_text_is_not(self):
        from roadwatch import collect, common
        rows = collect.parse_details(KML, seen="2026-12-31 13:45")
        by = {r["line"]: r for r in rows}
        self.assertEqual(sorted(by), [3, 4, 5, 7, 8, 9], "the line that only describes vehicles leaves nothing")
        self.assertEqual((by[3]["time"], by[3]["flags"], by[3]["lanes"]), ("2026-12-31 13:29", ["blocking"], 2))
        self.assertEqual(by[5]["lanes"], 3)
        self.assertEqual(by[4]["flags"], ["blocking", "all_lanes", "big_rig", "overturned"])
        self.assertNotIn("lanes", by[4])
        self.assertEqual(by[7]["flags"], ["tow"], "an ambulance that was declined is not one on its way")
        flags = lambda text: (collect.detail_row("X", "Dec 31 2026  1:29PM [1] " + text, "s") or {}).get("flags", [])
        self.assertEqual((flags("VEH ON SIDE OF RDWY"), flags("NEG ROLLOVER"), flags("VEH ON ITS SIDE"),
                          flags("SEMI ROLLOVER")), ([], [], ["overturned"], ["big_rig", "overturned"]))
        self.assertEqual(by[8]["flags"], ["lanes_open"])
        self.assertEqual((by[9]["type_from"], by[9]["type_to"]), ("1183-Trfc Collision-Unkn Inj", "1179"),
                         "the old type is the title of this incident; the new one is not a title seen yet: its code")
        known = collect.parse_details(KML, seen="2026-12-31 13:45", types={"1179-Trfc Collision-1141 Enrt"})
        self.assertEqual([r["type_to"] for r in known if r["line"] == 9], ["1179-Trfc Collision-1141 Enrt"])
        allowed = {"id", "time", "line", "seen", "flags", "lanes", "type_from", "type_to"}
        self.assertFalse([k for r in rows for k in r if k not in allowed])
        self.assertNotIn("7ABC123", str(rows))
        with TempData():
            inc = collect.Incidents()
            self.assertEqual(inc.add_details(rows), 0, "lines of an incident that is not kept are not kept")
            self.assertEqual(inc.add(collect.parse_incidents(KML, first_seen="2026-12-31 13:45")), 1)
            self.assertEqual((inc.add_details(rows), inc.add_details(rows)), (6, 0))
            self.assertEqual(len(common.read_jsonl(collect.details_path())), 6)

    def test_a_change_of_type_never_carries_typed_text(self):
        from roadwatch import collect
        a, b, c = "1183-Trfc Collision-Unkn Inj", "20002-Hit and Run No Injuries", "1182-Trfc Collision-No Inj"
        row = lambda text: collect.detail_row("X", "Dec 31 2026  1:43PM [9] " + text, "2026-12-31 13:45", {a, b, c})
        for text in (f"[Notification] [CHP]-Problem changed from {a} to {b} by CHP [Shared]",
                     f"[Notification] [CHP]-Problem changed from {a} to {b} by CHP",
                     f"[Notification] [CHP]-Problem changed from {a} to {b} [Shared]"):
            self.assertEqual((row(text)["type_from"], row(text)["type_to"]), (a, b), text)
        r = row("[Notification] [CHP]-Problem changed from FLOOD-Roadway Flooding to CLOSURE of a Road by CHP")
        self.assertEqual((r["type_from"], r["type_to"]), ("FLOOD", "CLOSURE"), "types not seen as a title: the code alone")
        # words after a type that still read like a type: the code alone, never the words
        r = row(f"[Notification] [CHP]-Problem changed from {a} to 1125-Traffic Hazard WHI EXAMPLE SD")
        self.assertEqual((r["type_from"], r["type_to"]), (a, "1125"))
        for text in (f"[Notification] [CHP]-Problem changed from {a} to {b} by CHP PER 19-S4 DRIVER IS JOHN EXAMPLE",
                     f"[Notification] [CHP]-Problem changed from {a} to {b} WHI EXAMPLE SD 7ABC123 LEFT THE SCENE HEADED EB",
                     f"PER UNIT Problem changed from {a} to RED EXAMPLE PK BLOCKING LN 2",
                     f"[Notification] [CHP]-Problem changed from {a} to {b} (CALLER: JOHN)"):
            self.assertNotIn("EXAMPLE", str(row(text)), text)
            self.assertNotIn("JOHN", str(row(text)), text)
            self.assertNotIn("flags", row(text) or {}, "a line about a change of type is not read for codes: " + text)


if __name__ == "__main__":
    unittest.main()
