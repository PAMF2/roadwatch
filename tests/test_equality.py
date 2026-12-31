"""roadwatch scores exactly like the research scorer.

`test_saved_case` needs nothing outside this folder: district 5, two hours of live files of 2026-12-30, the
research scorer's usual profile and its scores for them (made by `tests/research_equality.py --write-fixture`),
for the model of `manifest_r2.json` (the one the research scorer runs) and for the default model (the same
research scorer with the default model's file put in its place, `expected_r3.npz`).
`test_against_research_scorer` runs the research scorer itself on all live files and also checks the profile
builder; it runs only when the three folders are given:

  ROADWATCH_RESEARCH=...  ROADWATCH_LIVE=...  ROADWATCH_ARCHIVE=...  python -m unittest tests.test_equality
"""
import os
import unittest

import numpy as np

from helpers import Selected, TempData, equality_case


class Equality(unittest.TestCase):
    def test_saved_case(self):
        self._saved_case("expected_r3.npz")

    def test_saved_case_of_the_previous_model(self):
        with Selected("r2"):
            self._saved_case("expected.npz")

    def _saved_case(self, scores):
        from roadwatch import detect
        with TempData() as tmp:
            det = detect.Detector(download=False)
            day, usual, expected, r0, own = equality_case(tmp, det.S, scores)
            det._usual[day] = usual
            det.update()
            mine = det.day("score", day)[r0:r0 + len(expected)][:, own]
            fa, fb = np.isfinite(expected), np.isfinite(mine)
            self.assertGreater(int(fa.sum()), 1000)
            self.assertEqual(int((fa != fb).sum()), 0, "the same station-steps must be scored")
            self.assertLessEqual(float(np.abs(expected[fa] - mine[fa]).max()), 1e-6)

    @unittest.skipUnless(all(os.environ.get(k) for k in ("ROADWATCH_RESEARCH", "ROADWATCH_LIVE", "ROADWATCH_ARCHIVE")),
                         "research folder, live folder and archive folder not given")
    def test_against_research_scorer(self):
        import research_equality
        with Selected("r2"):                             # the research scorer runs the model of manifest_r2.json
            r = research_equality.compare(os.environ["ROADWATCH_RESEARCH"], os.environ["ROADWATCH_LIVE"],
                                          os.environ["ROADWATCH_ARCHIVE"])
        self.assertGreater(r["scores_compared"], 10000)
        self.assertEqual(r["scored_by_one_only"], 0)
        self.assertLessEqual(r["largest_score_difference"], 1e-6)
        self.assertEqual(r["largest_profile_difference"], 0.0)
        self.assertEqual(r["profile_cells_missing_in_one"], 0)
        self.assertEqual(r["alarms_research"], r["alarms_in_both"])
        self.assertEqual(r["alarms_roadwatch"], r["alarms_in_both"])


if __name__ == "__main__":
    unittest.main()
