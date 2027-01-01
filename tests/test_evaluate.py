"""`evaluate.link`: which logged incidents count as near an alarm in place and time. And what one cycle may hold in
memory: the logs are kept longer than the period the scoreboard is about, so every reader keeps the rows of its
period and no others, and the resampling does not grow with the number of rows."""
import datetime as dt
import os
import tracemalloc
import unittest

import numpy as np

from helpers import TempData
from roadwatch import common, evaluate

T0 = dt.datetime(2026, 12, 30, 8, 0)                       # the scores of the made-up period start here


def stamp(minutes_after_t0):
    return common.fmt(T0 + dt.timedelta(minutes=minutes_after_t0))


def alarm(at, level="day", pm=10.0, station=1, route=5, way="N"):
    """An alarm that comes out `at` minutes after T0 (its step starts 5 minutes before)."""
    return {"station": station, "district": 7, "time": stamp(at - 5), "alarm_time": stamp(at), "level": level,
            "score": 2.0, "speed_mph": 20.0, "usual_speed_mph": 60.0, "route": route, "direction": way, "abs_pm": pm,
            "lat": 34.0 + pm / 69.0, "lon": -118.0, "name": ""}


def incident(ident, at, seen=None, collision=True, lat=34.0, lon=-118.0):
    return {"id": ident, "type": "1183-Trfc Collision-Unkn Inj" if collision else "1125-Traffic Hazard",
            "collision": collision, "logged": stamp(at), "first_seen": stamp(at + 3 if seen is None else seen),
            "lat": lat, "lon": lon, "place": "I5 N / Somewhere", "route": 5, "direction": "N"}


def events_from(rows, level, start):
    """The events of one level that begin at `start` (minutes after T0) or later, as the scoreboard builds them."""
    ev = evaluate.build_events([a for a in rows if a["level"] == level], ["day", "week"], only=level)
    return [(e["time"], e["stations"], e["last_time"]) for e in ev if e["time"] >= stamp(start)]


class Resampling(unittest.TestCase):
    def test_blocks_give_the_numbers_of_one_draw(self):
        old = evaluate.BOOT_BLOCK
        self.addCleanup(setattr, evaluate, "BOOT_BLOCK", old)
        for n, block in ((1, old), (7, 10), (700, 2000), (5000, old), (5000, 3)):
            evaluate.BOOT_BLOCK = block
            hits = np.random.default_rng(n).random(n) < 0.3
            a, b = np.random.default_rng(5), np.random.default_rng(5)
            share, interval = evaluate._boot_share(hits, a)
            whole = hits.astype(float)[b.integers(0, n, (evaluate.BOOT, n))].mean(1)      # as it was: one draw
            self.assertEqual((share, interval), (float(hits.mean()), common.percentile_interval(whole)), (n, block))
            self.assertEqual(a.integers(0, 1 << 30), b.integers(0, 1 << 30), "the generator is left where it was left")
        self.assertEqual(evaluate._boot_share([], np.random.default_rng(0)), (None, None))

    def test_memory_does_not_grow_with_the_rows(self):
        hits = np.zeros(100_000)                            # one draw of 1,000 x 100,000 would take 1.6 GB
        hits[::7] = 1
        tracemalloc.start()
        try:
            share, interval = evaluate._boot_share(hits, np.random.default_rng(0))
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertLess(peak, 16e6)
        self.assertTrue(interval[0] < share < interval[1])


class Readers(unittest.TestCase):
    def setUp(self):
        tmp = TempData()
        self.tmp = tmp.__enter__()
        self.addCleanup(tmp.__exit__)
        self.t0 = evaluate.minutes(stamp(0))

    def test_incident_log_keeps_the_period_and_counts_the_whole_file(self):
        rows = [incident("OLD", -30000, collision=True), incident("EARLY", -91), incident("EDGE", -90, collision=False),
                {**incident("NOTIME", 5), "logged": None}, incident("IN", 40, seen=-40000), incident("OLDER", -50000)]
        common.append_jsonl(evaluate.incidents_path(), rows)
        got, facts = evaluate.read_log(self.t0 - 90)
        self.assertEqual([r["id"] for r in got], ["EDGE", "IN"], "from the minute asked for on, in the order of the file")
        self.assertEqual([r["_t"] - self.t0 for r in got], [-90.0, 40.0])
        self.assertEqual(facts, {"all": 5, "collisions": 4, "first_seen": self.t0 - 49997},
                         "the counts and the first sighting are those of the whole file")
        self.assertEqual(len(evaluate.read_log()[0]), 5, "no minute asked for: every incident with a time")

    def test_alarms_are_read_back_as_far_as_the_events_need_and_no_further(self):
        far = [alarm(-3 * 1440 + 10 * k, pm=50.0, route=99) for k in range(30)]          # three days before, another road
        calm = [alarm(-400, level="week", pm=10.0), alarm(-200, level="week", pm=30.0), alarm(20, level="week", pm=30.0)]
        period = [alarm(30, pm=200.0), alarm(45, pm=200.5), alarm(300, pm=80.0)]
        common.append_jsonl(evaluate.alarms_path(), far + calm + period)
        rows, counts = evaluate.read_alarms(self.t0)
        self.assertEqual(counts, {"day": 33, "week": 3}, "the counts are those of the whole file")
        self.assertEqual(len(rows), 6)
        self.assertGreaterEqual(min(a["alarm_time"] for a in rows), stamp(-evaluate.LOOK_BACK_MIN - 60),
                                "nothing older than the look-back is held")
        # a queue that lasts: an alarm every 10 minutes at one place, from 8 hours before the period into it.
        # Events end an hour after their first alarm, so where the events of the period begin depends on where the
        # chain began: read from 7 hours back it would begin at 08:00, and the whole file says 08:10
        chain = [alarm(-480 + 10 * k, pm=120.0, station=2) for k in range(55)]
        common.append_jsonl(evaluate.alarms_path(), chain)
        everything = far + calm + period + chain
        short = [a for a in everything if a["alarm_time"] >= stamp(-evaluate.LOOK_BACK_MIN - 60)]
        self.assertNotEqual(events_from(short, "day", 0), events_from(everything, "day", 0), "the case has teeth")
        self.assertFalse(evaluate._whole_events(short, self.t0 - evaluate.LOOK_BACK_MIN, self.t0))
        rows, counts = evaluate.read_alarms(self.t0)
        self.assertEqual(counts, {"day": 88, "week": 3})
        for level in ("day", "week"):
            self.assertEqual(events_from(rows, level, 0), events_from(everything, level, 0), level)
        self.assertIn(stamp(10), [e[0] for e in events_from(rows, "day", 0)])
        self.assertEqual(len(rows), 6 + 55, "read again from a day back: the chain is whole, the other road stays out")
        self.assertGreaterEqual(min(a["alarm_time"] for a in rows), stamp(-4 * evaluate.LOOK_BACK_MIN - 60))

    def test_scoreboard_holds_the_period_only(self):
        """Twenty days of older alarms and incidents in the files change the counts of the whole file and nothing
        else, and no step of the scoreboard is handed a row from before its period."""
        S = evaluate.load_stations()
        j = int(np.nonzero(S.lat.notna().values & (S.fwy.values == 80))[0][0])
        s = S.iloc[j]
        score = np.full((common.DAY, len(S)), np.nan, np.float32)
        score[96:150, j] = 0.0                                                            # 08:00 to 12:30
        os.makedirs(os.path.join(self.tmp, "state"))
        np.save(os.path.join(self.tmp, "state", "score_20261230.npy"), score)
        here = lambda at, level="day": {**alarm(at, level, float(s.abs_pm), int(s.id), int(s.fwy), s["dir"]),
                                        "lat": float(s.lat), "lon": float(s.lon)}
        near = lambda ident, at, **k: {**incident(ident, at, lat=float(s.lat) + 0.002, lon=float(s.lon), **k),
                                       "route": int(s.fwy), "direction": s["dir"]}
        alarms = [here(70), here(75, "week"), here(150)]
        log = [near("C1", 60, seen=-120), near("H1", 200, collision=False)]
        common.append_jsonl(evaluate.alarms_path(), alarms)
        common.append_jsonl(evaluate.incidents_path(), log)
        short = evaluate.scoreboard()
        self.assertEqual((short["tiers"]["day"]["precision"]["with_collision"], short["tiers"]["day"]["found"]["found"],
                          short["incidents"]["all"], short["tiers"]["day"]["alarms"]), (1, 1, 2, 2))

        older_alarms = [here(-1440 * d + m) for d in range(2, 22) for m in (70, 100, 600)]
        older_log = [near(f"O{d}-{m}", -1440 * d + m) for d in range(2, 22) for m in (60, 300)]
        for p, old, new in ((evaluate.alarms_path(), older_alarms, alarms), (evaluate.incidents_path(), older_log, log)):
            os.remove(p)
            common.append_jsonl(p, old + new)
        held = {"alarms": [], "incidents": []}
        build, link = evaluate.build_events, evaluate.link

        def build_events(rows, *a, **k):
            held["alarms"] += [r["alarm_time"] for r in rows]
            return build(rows, *a, **k)

        def link_(lat, lon, t, incidents, *a, **k):
            held["incidents"] += [r["logged"] for r in incidents]
            return link(lat, lon, t, incidents, *a, **k)

        evaluate.build_events, evaluate.link = build_events, link_
        self.addCleanup(setattr, evaluate, "build_events", build)
        self.addCleanup(setattr, evaluate, "link", link)
        long = evaluate.scoreboard()
        self.assertGreaterEqual(min(held["alarms"]), stamp(5 - evaluate.LOOK_BACK_MIN - 60),
                                "the first scored step gives its alarm at 08:05; alarms are held from 7 hours before")
        self.assertGreaterEqual(min(held["incidents"]), stamp(5 - 90), "incidents from 90 minutes before the period")
        self.assertEqual((long["incidents"]["all"], long["tiers"]["day"]["alarms"]), (42, 62), "counts of the whole file")
        for sb in (short, long):
            sb.pop("built")
            sb["incidents"].pop("all"), sb["incidents"].pop("collisions"), sb["period"].pop("incidents_from")
            for t in sb["tiers"].values():
                t.pop("alarms")
        self.assertEqual(long, short)

    def test_tail_holds_its_hours_only(self):
        """The rows of the last hours for the page, the explanations and the alerts: older rows are never held,
        also on the first read of a long file, and a line still being written waits."""
        p = os.path.join(self.tmp, "rows.jsonl")
        at = lambda hours: common.fmt(common.now_pacific() - dt.timedelta(hours=hours))
        common.append_jsonl(p, [{"id": i, "at": at(h)} for i, h in enumerate((100, 30, 26.5, 40, 1))])
        tail = common.Tail(lambda: p, "at", hours=27)
        ids = lambda: [r["id"] for r in tail.get()]
        self.assertEqual(ids(), [2, 4])
        with open(p, "a", encoding="utf-8", newline="\n") as f:
            f.write('{"id": 5, "at": "%s"}\n{"id": 6, "at": "%s"' % (at(0), at(0)))
        self.assertEqual(ids(), [2, 4, 5])
        with open(p, "a", encoding="utf-8", newline="\n") as f:
            f.write('}\nnot a row\n{"id": 7, "at": "%s"}\n' % at(50))
        self.assertEqual(ids(), [2, 4, 5, 6], "the finished line is read once; an old row that comes late is not held")

    def test_detector_remembers_the_last_days_only(self):
        from roadwatch import detect, explain
        self.assertGreaterEqual(detect.SEEN_DAYS, explain.CHANCE_DAYS + 2,
                                "the chance reference asks about alarms up to CHANCE_DAYS before an event of the last day")
        days = (40, 24, 23, 10, 0)                           # before the newest alarm
        common.append_jsonl(evaluate.alarms_path(), [alarm(-1440 * d + 30, station=d) for d in days])
        det = detect.Detector(download=False)
        self.assertEqual(sorted(s[0] for s in det.seen), [0, 10, 23], "counted back from the day of the newest alarm")
        det._remember([(99, stamp(1440 * 13), "day")])       # 13 days on: the one from 23 days before goes
        self.assertEqual(sorted(s[0] for s in det.seen), [0, 10, 99])
        det._remember([(5, stamp(-1440 * 2), "day")])        # an older step scored again: kept, nothing forgotten
        self.assertEqual(sorted(s[0] for s in det.seen), [0, 5, 10, 99])


def _inc(lat, lon, t):
    return {"lat": lat, "lon": lon, "_t": t}


class Link(unittest.TestCase):                    # a test case, so that `python -m unittest` runs these too
    def test_link_keeps_window_edges_and_radius_whatever_the_order_of_the_log(self):
        # about 111 m per 0.001 degree of latitude; the log is not in time order
        incidents = [_inc(34.000, -118.0, 160.0),     # 0: 60 min after, at the place        -> edge of `after`, kept
                     _inc(34.001, -118.0, 70.0),      # 1: 30 min before, 111 m away         -> edge of `before`, kept
                     _inc(34.000, -118.0, 160.5),     # 2: half a minute past the window     -> out
                     _inc(34.100, -118.0, 100.0),     # 3: same minute, 11 km away           -> out
                     _inc(34.000, -118.0, 69.0)]      # 4: a minute too early                -> out
        lat = np.array([34.0, 34.0, np.nan, 34.0])
        lon = np.array([-118.0, -118.0, -118.0, -118.0])
        t = np.array([100.0, 5000.0, 100.0, np.nan])
        got = evaluate.link(lat, lon, t, incidents, 30, 60, radius=3000)
        assert [list(js) for js in got] == [[0, 1], [], [], []]

    def test_link_with_no_incidents_or_no_points(self):
        assert [list(js) for js in evaluate.link([34.0], [-118.0], [0.0], [], 30, 60)] == [[]]
        assert evaluate.link([], [], [], [_inc(34.0, -118.0, 0.0)], 30, 60) == []
