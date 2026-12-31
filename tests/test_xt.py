"""The opt-in research booster (`--model xt203`): its inputs equal the research code's, and model selection.

`tests/fixtures/xt/case.npz` holds 2 hours (9 December 2026, 07:00 to 09:00) of one corridor of the 2026 archive
with the inputs that the research function `common.features(..., profile=True)` returned for them (Caltrans values
and numbers computed from them; no output of the booster).

Two more files hold outputs of the booster and are therefore not part of the public repository (licence, see the
README; both are in `.gitignore`): `booster_scores.npz`, the booster's scores of those rows, and `live_expected.npz`,
the scores that the research code gave for the saved live files of `tests/fixtures/equality/` (with that case's
usual values). All three were written by `check_feats.py` and `make_bundle.py` of the integration work. The tests
that score need the `xgboost` package, the booster file and these two files; they are skipped without any of them.
"""
import json
import os
import unittest

import numpy as np

from helpers import FIXTURES, Selected, TempData, equality_case

from roadwatch import common, features_xt as fx

MODEL = "xt203"
MANIFEST = os.path.join(common.MODEL_DIR, f"manifest_{MODEL}.json")


BOOSTER_SCORES = os.path.join(FIXTURES, "xt", "booster_scores.npz")
LIVE_EXPECTED = os.path.join(FIXTURES, "xt", "live_expected.npz")


def _booster_ready():
    try:
        import xgboost  # noqa: F401
    except ImportError:
        return False
    with open(MANIFEST, encoding="utf-8") as f:
        return os.path.exists(os.path.join(common.MODEL_DIR, json.load(f)["file"]))


def _needs(p):
    return unittest.skipUnless(os.path.exists(p), f"{os.path.basename(p)} holds outputs of the booster and is not published")


def case():
    with np.load(os.path.join(FIXTURES, "xt", "case.npz")) as f:
        return {k: f[k] for k in f.files}


class Inputs(unittest.TestCase):
    def test_inputs_equal_research_inputs(self):
        z = case()
        f32 = lambda k: z[k].astype(np.float32)
        nb = {k: z["nb_" + k] for k in fx.NEIGHBOURS}
        X = fx.build(f32("V"), f32("O"), f32("Q"), [f32("PV"), f32("PO"), f32("PQ")], nb, z["dist_up"], z["dist_dn"],
                     z["tod"], z["dow"], (z["ti"], z["si"]))
        self.assertEqual(X.shape, (len(z["ti"]), 127))
        self.assertEqual(len(fx.names()), 127)
        self.assertGreater(len(z["ti"]), 5000)
        self.assertTrue(np.array_equal(X, z["X"], equal_nan=True), "every input must equal the research input")

    def test_neighbours_follow_the_direction_of_travel_and_the_3_mile_rule(self):
        #          0     1     2     3     4      5 (not measuring)   6 (other direction)
        pm = np.array([1.0, 2.0, 2.5, 6.0, 9.5, 2.2, 2.4])
        fwy = np.array([5, 5, 5, 5, 5, 5, 5])
        d = np.array(["N", "N", "N", "N", "N", "N", "S"])
        valid = np.array([1, 1, 1, 1, 1, 0, 1], bool)
        nb = fx.chain(fwy, d, pm, valid)
        self.assertEqual(nb["dn1"].tolist(), [1, 2, -1, -1, -1, 2, -1])       # 2 -> 3 is 3.5 miles: absent
        self.assertEqual(nb["up1"].tolist(), [-1, 0, 1, -1, -1, 1, -1])
        self.assertEqual(nb["dn2"].tolist(), [2, 3, -1, -1, -1, 3, -1])       # 1 -> 3 is 4 miles, within 6
        self.assertEqual(nb["up2"].tolist(), [-1, -1, 0, -1, -1, 0, -1])
        south = fx.chain(np.array([5, 5]), np.array(["S", "S"]), np.array([1.0, 2.0]), np.ones(2, bool))
        self.assertEqual(south["dn1"].tolist(), [-1, 0], "southbound traffic runs to the smaller postmile")

    def test_usual_value_needs_three_weeks(self):
        w = lambda v: np.full((290, 2), v, np.float32)
        weeks = [w(60), w(50), w(70), w(64)]
        weeks[3][:, 1] = np.nan
        weeks[2][:, 1] = np.nan                       # station 1 measured in 2 of the 4 weeks only
        u = fx.usual_from_weeks(weeks)
        self.assertEqual(u.shape, (288, 2))
        self.assertTrue(np.allclose(u[:, 0], 62.0))   # median of 50, 60, 64, 70
        self.assertTrue(np.isnan(u[:, 1]).all())

    def test_only_measured_values_are_read(self):
        obs = np.array([[100, 49, 100]], np.uint8)
        v, o, q = fx.measured(np.array([[60.0, 60.0, 0.0]]), np.ones((1, 3)), np.ones((1, 3)), obs)
        self.assertEqual(np.isfinite(v).tolist(), [[True, False, False]])
        self.assertEqual(np.isfinite(o).tolist(), [[True, False, False]])


class Selection(unittest.TestCase):
    def test_default_model_is_a_2026_model_and_every_bundle_file_matches_its_manifest(self):
        from roadwatch.model import sha256
        self.assertIsNone(os.environ.get("ROADWATCH_MANIFEST"))
        with open(common.manifest_file(), encoding="utf-8") as f:
            m = json.load(f)
        self.assertNotIn("inputs", m, "the default model must not be the research booster (licence)")
        self.assertNotIn("licence", m)
        self.assertIs(m["sealed_test"]["sealed"], False, "the default model's test days had been scored before")
        for name in ("manifest.json", "manifest_r2.json", "manifest_round1.json", f"manifest_{MODEL}.json"):
            with open(os.path.join(common.MODEL_DIR, name), encoding="utf-8") as f:
                m = json.load(f)
            for part in (m, m["stations"]):
                p = os.path.join(common.MODEL_DIR, part["file"])
                if os.path.exists(p):                      # the research booster may be absent (licence)
                    self.assertEqual(sha256(p), part["sha256"], p)

    def test_research_manifest_states_its_licence_and_is_not_the_default(self):
        with Selected(MODEL):
            self.assertEqual(os.path.basename(common.manifest_file()), f"manifest_{MODEL}.json")
            with open(common.manifest_file(), encoding="utf-8") as f:
                m = json.load(f)
        self.assertEqual(m["inputs"], "xt127")
        self.assertIn("CC BY-NC 4.0", m["licence"]["training_data"])
        self.assertFalse(m["licence"]["commercial_use"])
        self.assertEqual(len(m["sha256"]), 64)

    def test_model_change_sets_the_tracker_history_aside(self):
        from roadwatch import detect, drift
        from roadwatch.common import path, write_json
        with TempData():
            det = detect.Detector(download=False)
            drift.save_hist(1000, np.zeros((2, 2), np.float32))
            write_json(det.state_path, {"ingested": [], "last_scored": {}, "newest": {}, "model": "another",
                                        "model_name": "other_model"})
            detect.Detector(download=False)
            self.assertFalse(os.path.exists(drift.hist_path(1000)), "scores of another model must not set thresholds")
            self.assertTrue(os.path.exists(path("drift", "other_model", os.path.basename(drift.hist_path(1000)))))

    def test_switching_back_and_forth_keeps_every_alarm_of_both_models(self):
        from roadwatch import detect
        from roadwatch.common import append_jsonl, path, read_jsonl, write_json
        from roadwatch.model import Model
        live = lambda: [a["id"] for a in read_jsonl(detect.alarms_path())]
        kept = lambda m: [a["id"] for a in read_jsonl(path(f"alarms_{m}.jsonl"))]
        with TempData():
            det = detect.Detector(download=False)                      # the default model, A
            a = det.M.name
            with Selected("r2"):
                b = Model().name
            self.assertNotEqual(a, b)
            write_json(det.state_path, {"ingested": [], "last_scored": {}, "newest": {},
                                        "model": det.M.manifest["sha256"], "model_name": a})
            for sel, mine, n in ((None, a, 1), ("r2", b, 2), (None, a, 3), ("r2", b, 4)):      # A, B, A, B
                if sel:
                    with Selected(sel):
                        detect.Detector(download=False)
                else:
                    detect.Detector(download=False)
                self.assertEqual(live(), [], "the model that takes over starts with no alarm of the other")
                append_jsonl(detect.alarms_path(), [{"id": n, "station": 1, "time": "t", "level": "day", "model": mine}])
            detect.Detector(download=False)                                                    # back to A once more
            self.assertEqual(kept(a), [1, 3])
            self.assertEqual(kept(b), [2, 4])


@unittest.skipUnless(_booster_ready(), "xgboost or the booster file is not installed")
class Booster(unittest.TestCase):
    @_needs(BOOSTER_SCORES)
    def test_scores_of_the_saved_rows(self):
        from roadwatch.model import Model
        z = case()
        with np.load(BOOSTER_SCORES) as f:
            score = f["score"]
        with Selected(MODEL):
            M = Model()
        self.assertLessEqual(float(np.abs(M.predict(z["X"]) - score).max()), 1e-5)

    @_needs(LIVE_EXPECTED)
    def test_live_files_score_like_the_research_code(self):
        from roadwatch import detect
        with np.load(LIVE_EXPECTED) as f:
            expected = f["scores"]
        with Selected(MODEL), TempData() as tmp:
            det = detect.Detector(download=False)
            day, usual, _, r0, own = equality_case(tmp, det.S)
            for k, src in zip(fx.USUAL_KEYS, ("speed", "occ", "flow")):     # the saved case's usual values stand in
                usual[k] = usual[src]
            det._usual[day] = usual
            first = det.update()
            mine = det.day("score", day)[r0:r0 + len(expected)][:, own]
            fa, fb = np.isfinite(expected), np.isfinite(mine)
            self.assertGreater(int(fa.sum()), 1000)
            self.assertEqual(int((fa != fb).sum()), 0, "the same station-steps must be scored")
            self.assertLessEqual(float(np.abs(expected[fa] - mine[fa]).max()), 1e-5)
            self.assertEqual(det.update()["alarms"], 0, "a second cycle writes nothing twice")
            self.assertEqual(len(common.read_jsonl(detect.alarms_path())), first["alarms"])


@unittest.skipUnless(os.environ.get("ROADWATCH_XT_RESEARCH"), "research folder of the XTraffic study not given")
class AgainstResearchCode(unittest.TestCase):
    def test_inputs_and_neighbours(self):
        import sys
        sys.path.insert(0, os.environ["ROADWATCH_XT_RESEARCH"])
        import common as research
        z = case()
        self.assertEqual(fx.names(), research.feature_names(True))
        f32 = lambda k: z[k].astype(np.float32)
        nb = {k: z["nb_" + k] for k in fx.NEIGHBOURS}
        args = (f32("V"), f32("O"), f32("Q"))
        P = (f32("PV"), f32("PO"), f32("PQ"))
        a = fx.build(*args, list(P), nb, z["dist_up"], z["dist_dn"], z["tod"], z["dow"], (z["ti"], z["si"]))
        b = research.features(*args, P, nb, z["dist_up"], z["dist_dn"], z["tod"], z["dow"], (z["ti"], z["si"]))
        self.assertTrue(np.array_equal(a, b, equal_nan=True))
        mine = fx.chain(z["fwy"], z["dir"], z["abs_pm"], z["good"])
        theirs = research.chain(z["fwy"], z["dir"], z["abs_pm"], z["good"])
        for k in theirs:
            self.assertTrue((mine[k] == theirs[k]).all(), k)


if __name__ == "__main__":
    unittest.main()
