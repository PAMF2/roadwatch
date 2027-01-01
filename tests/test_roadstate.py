"""Beside the impact of a logged collision: the strict match of a message sign, the codes of the dispatcher's lines
per incident, the time a log entry leaves the feed, and the state of the road by the loops."""
import unittest

import numpy as np

from helpers import TempData
from test_triage import G0, KML, arrays, logged, made_up_road

nan = np.nan


class SignMatch(unittest.TestCase):
    """Route 5 north runs to larger postmiles: upstream of a collision at postmile 15 is postmile 14, 13 ..."""

    def setUp(self):
        from roadwatch import fuse
        from roadwatch.explain import Road
        self.fuse, self.road = fuse, Road(made_up_road())

    def collision(self, ident="C", way="N", pm=15.0, at="2026-12-30 10:00"):
        return {"id": ident, "logged": at, "route": 5, "direction": way, "lat": 34 + pm / 69.0, "lon": -118.0}

    def sign(self, way="N", pm=12.0, since="2026-12-30 10:15", text="CRASH AHEAD / LEFT LANE BLKD", route=5):
        return {"id": "1", "route": route, "direction": way, "lat": 34 + pm / 69.0, "lon": -118.0, "name": "a sign",
                "message": text, "since": since, "until": "2026-12-30 10:40", "district": 7}

    def match(self, sign, *collisions):
        return self.fuse.match_signs(self.road, list(collisions) or [self.collision()], [sign])

    def test_direction_and_route(self):
        m = self.match(self.sign())["C"]
        self.assertEqual((m["message"], m["minutes_after_log"], m["lanes"], m["since"]),
                         ("CRASH AHEAD / LEFT LANE BLKD", 15, True, "2026-12-30 10:15"))
        self.assertAlmostEqual(m["km_upstream"], 3 * 1.609, places=1)
        self.assertEqual(self.match(self.sign(way="S")), {}, "a sign for the other side of the road")
        self.assertEqual(self.match(self.sign(), self.collision(way=None)), {}, "the log names no direction: no match")
        self.assertEqual(self.match(self.sign(route=10, way="E")), {}, "another route")
        self.assertEqual(self.match(self.sign(text="WATCH FOR / FLOODING / REDUCE SPEED")), {}, "not a crash text")
        self.assertFalse(self.match(self.sign(text="COLLISION / AHEAD / PREPARE / TO STOP"))["C"]["lanes"])
        self.assertIn("C", self.match(self.sign(text="CRASH N-5 / PAST MAIN ST / LEFT LANE BLKD")))
        self.assertEqual(self.match(self.sign(text="INCIDENT / W134 BUENA VISTA / 3 LT LANES BLKD")), {},
                         "the text names another road: the crash is not on this one")

    def test_upstream_only_and_not_too_far(self):
        self.assertIn("C", self.match(self.sign(pm=15.0)), "at the collision")
        self.assertEqual(self.match(self.sign(pm=16.0)), {}, "a mile past the collision: drivers there have passed it")
        self.assertIn("C", self.match(self.sign(pm=9.0)), "6 miles = 9.7 km before it")
        self.assertEqual(self.match(self.sign(pm=8.5)), {}, "6.5 miles = 10.5 km before it")
        # southbound traffic runs to smaller postmiles: upstream is the larger postmile
        south = self.collision(way="S")
        self.assertIn("C", self.match(self.sign(way="S", pm=18.0), south))
        self.assertEqual(self.match(self.sign(way="S", pm=12.0), south), {})

    def test_time_edges(self):
        at = lambda hm: self.match(self.sign(since="2026-12-30 " + hm))
        self.assertEqual(at("09:50")["C"]["minutes_after_log"], -10, "first seen 10 minutes before the log")
        self.assertEqual(at("09:49"), {})
        self.assertEqual(at("12:00")["C"]["minutes_after_log"], 120)
        self.assertEqual(at("12:01"), {})

    def test_one_sign_text_counts_for_one_collision(self):
        near, far = self.collision("NEAR", pm=14.0), self.collision("FAR", pm=16.0)
        self.assertEqual(list(self.match(self.sign(), far, near)), ["NEAR"], "the nearest one ahead of the sign")
        two = self.fuse.match_signs(self.road, [self.collision()], [self.sign(pm=10.0, text="INCIDENT AHEAD"), self.sign()])
        self.assertEqual(two["C"]["message"], "CRASH AHEAD / LEFT LANE BLKD", "of two signs the nearer one is shown")


class Flags(unittest.TestCase):
    def test_flags_from_coded_lines(self):
        from roadwatch import collect, fuse
        rows = collect.parse_details(KML, seen="2026-12-31 13:45")
        line = lambda n, clock, text: collect.detail_row("261231XX0001", f"Dec 31 2026  {clock} [{n}] {text}", "2026-12-31 13:53")
        rows += [line(10, "1:50PM", "SIG ALERT ISSUED"), line(11, "1:51PM", "1141 ENRT"), line(12, "1:52PM", "#1 LN BLOCKED")]
        f = collect.flags_of(rows)["261231XX0001"]
        self.assertEqual(sorted(f), ["ambulance", "blocking", "lanes", "lanes_open", "sigalert"])
        self.assertEqual(f["blocking"], {"time": "2026-12-31 13:29", "seen": "2026-12-31 13:45"}, "the first mention")
        self.assertEqual(f["lanes"], {"time": "2026-12-31 13:29", "seen": "2026-12-31 13:45", "n": 2, "max": 3},
                         "the first number stated, and the largest")
        self.assertEqual((f["lanes_open"]["time"], f["sigalert"]["time"]), ("2026-12-31 13:40", "2026-12-31 13:50"))
        self.assertEqual(f["ambulance"], {"time": "2026-12-31 13:51", "seen": "2026-12-31 13:53"},
                         "the ambulance that was declined at 13:36 is not one")
        again = collect.flags_of(collect.parse_details(KML, seen="2026-12-31 13:49"), {"261231XX0001": dict(f)})
        self.assertEqual(again["261231XX0001"], f, "a line read again keeps the time it was first seen")
        self.assertNotIn("EXAMPLE", str(f))
        self.assertEqual(collect.flags_of([line(2, "1:29PM", "VEH ON RS"), line(3, "1:30PM", "1185 ENRT")]), {},
                         "codes that are not among the five leave no entry")
        early = lambda logged_at: fuse.blocking_early(f, logged_at)
        self.assertEqual((early("2026-12-31 13:27"), early("2026-12-31 13:24"), early("2026-12-31 13:23")),
                         (True, True, False), "written at most 5 minutes after the logged minute")
        self.assertFalse(fuse.blocking_early(None, "2026-12-31 13:27"))
        self.assertFalse(fuse.blocking_early({"lanes_open": f["lanes_open"]}, "2026-12-31 13:38"))


    def test_blocking_denied_or_doubted_is_not_blocking(self):
        from roadwatch import collect
        flags = lambda text: (collect.detail_row("X", "Dec 31 2026  1:29PM [1] " + text, "s") or {}).get("flags", [])
        for text in ("NOT BLOCKING", "VEH NOT BLKG LNS", "UNK IF BLKG", "RP NOT SURE IF BLOCKING", "NO LANES BLOCKED",
                     "NEG BLKING", "NEG LNS BLOCKED", "UNKNOWN IF BLOCKING"):
            self.assertNotIn("blocking", flags(text), text)
        for text in ("UNK WHICH LANE VEH IS BLKG", "BLKD #2 LN", "2 LNS BLK'D", "VEH BLKG #1", "BLOCKING SLOW LN",
                     "NEG INJ, VEH BLKG #2", "NOT BLKG #1 // NOW BLKG #2", "NO INJ // BLOCKING HOV"):
            self.assertIn("blocking", flags(text), text)
        self.assertEqual(flags("ALL LNS BLKD"), ["blocking", "all_lanes"])
        self.assertEqual(collect.detail_row("X", "Dec 31 2026  1:29PM [1] NO LANES 1 AND 2 BLOCKED", "s"), None,
                         "no lane count from a line that denies it")


OTHER = KML.replace("261231XX0001", "261231XX0002")
feed = lambda *marks: "<kml><Document>" + "".join(marks) + "</Document></kml>"


class CloseTime(unittest.TestCase):
    def test_stored_when_the_entry_leaves_the_feed_not_when_a_fetch_fails(self):
        import datetime as dt
        from roadwatch import collect, common
        answers = [("2026-12-31 13:44", "")]                     # (clock, what the feed gives)

        def http_get(*a, **k):
            if isinstance(answers[0][1], Exception):
                raise answers[0][1]
            return answers[0][1].encode()

        def fetch(inc, clock, answer):
            answers[:] = [("2026-12-31 " + clock, answer)]
            return inc.fetch()

        old = collect.http_get, collect.now_pacific
        collect.http_get = http_get
        collect.now_pacific = lambda: dt.datetime.strptime(answers[0][0], "%Y-%m-%d %H:%M")
        closes = lambda: common.read_jsonl(collect.closes_path())
        try:
            with TempData():
                inc = collect.Incidents()
                self.assertEqual(fetch(inc, "13:45", feed(KML, OTHER)), 2)
                self.assertEqual(sorted(common.read_json(collect.open_path())["open"]), ["261231XX0001", "261231XX0002"])
                with self.assertRaises(OSError):
                    fetch(inc, "13:49", OSError("timed out"))
                fetch(inc, "13:53", feed())                                   # an answer without any entry
                fetch(inc, "13:57", feed(KML, OTHER)[:-30])                   # an answer cut before its end
                self.assertEqual(closes(), [], "a failed, empty or cut fetch closes nothing")
                self.assertEqual(collect.log_state()["fetched"], "2026-12-31 13:45", "and is not a good fetch")
                changed = KML.replace('iw-title">1183-Trfc Collision-Unkn Inj', 'iw-title">1179-Trfc Collision-1141 Enrt')
                fetch(inc, "14:01", feed(changed, OTHER))
                self.assertEqual(closes(), [])
                inc = collect.Incidents()                                     # a restart between two fetches
                fetch(inc, "14:05", feed(OTHER))
                rows = closes()
                self.assertEqual([(r["id"], r["last_seen"], r["gone"], r["type"], r["logged"]) for r in rows],
                                 [("261231XX0001", "2026-12-31 14:01", "2026-12-31 14:05", "1179-Trfc Collision-1141 Enrt",
                                   "2026-12-31 13:27")], "the last fetch that held it, the first without it, its last type")
                self.assertEqual(rows[0]["flags"]["blocking"], {"time": "2026-12-31 13:29", "seen": "2026-12-31 13:45"},
                                 "the codes, with the fetch that first held the line")
                self.assertNotIn("EXAMPLE", str(rows))
                fetch(inc, "14:09", feed(OTHER))
                self.assertEqual(len(closes()), 1, "written once")
                state = collect.log_state(closes())
                self.assertEqual((state["fetched"], list(state["open"]), list(state["closed"])),
                                 ("2026-12-31 14:09", ["261231XX0002"], ["261231XX0001"]))
                self.assertEqual(common.read_jsonl(collect.incidents_path())[0]["type"], "1183-Trfc Collision-Unkn Inj",
                                 "the incident row keeps the type it was first seen with")
        finally:
            collect.http_get, collect.now_pacific = old


class RoadState(unittest.TestCase):
    def state(self, q):
        from roadwatch import triage
        return triage.road_state(np.array(q, float))

    def test_states(self):
        self.assertEqual(self.state([0, 0, 0]), {"state": "no queue"})
        self.assertEqual(self.state([0, 1, 1, 0]), {"state": "still slow", "first": 1, "last": 2})
        self.assertEqual(self.state([0, 1, 1, 0, 0]), {"state": "still slow", "first": 1, "last": 2},
                         "10 minutes without a queue are not 15")
        self.assertEqual(self.state([0, 1, 1, 0, 0, 0]), {"state": "flowing again", "first": 1, "last": 2})
        self.assertEqual(self.state([1, 0, 0, 0, 0, 1])["state"], "still slow", "the queue came back")
        self.assertEqual(self.state([0] * 12 + [1, 1]), {"state": "no queue"},
                         "a queue that begins more than an hour after the log is not followed")
        self.assertEqual(self.state([0] * 11 + [1, 1, 1])["state"], "still slow")
        self.assertEqual(self.state([1]), {"state": "still slow", "first": 0, "last": 0})

    def test_steps_that_are_not_known(self):
        self.assertIsNone(self.state([]))
        self.assertIsNone(self.state([1, nan, nan, nan]), "no station at the scene measured in the last 15 minutes")
        self.assertEqual(self.state([1, nan, nan, 0])["state"], "still slow", "an unknown step counts as the one before")
        self.assertEqual(self.state([1, nan, nan, 0, 0, 0]), {"state": "flowing again", "first": 0, "last": 2})
        self.assertEqual(self.state([nan, nan, 0, 0, 0]), {"state": "no queue"})

    def test_queue_at_the_scene_on_a_made_up_road(self):
        from roadwatch import triage
        from roadwatch.explain import Road
        S = made_up_road()
        road, col = Road(S), {(r.dir, int(r.abs_pm)): i for i, r in S.iterrows()}
        c = [{"id": "A", "logged": logged(G0 + 1), "route": 5, "direction": "N", "lat": 34 + 15.2 / 69.0, "lon": -118.0}]
        run = lambda A, newest: triage.measure(road, A["speed"], A["flow"], A["usual"], A["obs"], G0, newest, c)["A"]["road"]
        A = arrays(S, steps=9)
        self.assertEqual(run(A, G0 + 3), {"state": "no queue"})
        A["speed"][:, col["N", 11]] = 30.0                     # 4.2 miles upstream: not the scene
        A["speed"][:, col["S", 15]] = 30.0                     # the other side of the road
        self.assertEqual(run(A, G0 + 3), {"state": "no queue"})
        A["speed"][2:5, col["N", 14]] = 48.0                   # 1.2 miles upstream at 80% of usual, steps 2 to 4
        self.assertEqual(run(A, G0 + 3), {"state": "still slow", "first": G0 + 2, "last": G0 + 3})
        self.assertEqual(run(A, G0 + 6), {"state": "still slow", "first": G0 + 2, "last": G0 + 4})
        self.assertEqual(run(A, G0 + 7), {"state": "flowing again", "first": G0 + 2, "last": G0 + 4})
        A["speed"][2:5, col["N", 14]] = 49.0
        self.assertEqual(run(A, G0 + 7), {"state": "no queue"}, "81% of usual is not slow")
        for pm in (14, 15, 16):                                # nothing measures from 0.5 mile past it to 2 miles before
            A["obs"][:, col["N", pm]] = 0
        self.assertIsNone(run(A, G0 + 7))


if __name__ == "__main__":
    unittest.main()
