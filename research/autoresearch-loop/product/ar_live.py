"""Drop-in model of the autoresearch winner for the live scorer (../2024-dispatch-log/score_live.py).

The winner is an XGBoost booster on the SAME 127 inputs, in the same order, as `common.features(..., profile=True)`
of the base work (checked equal on 5,000 rows by `test_feats.py`), so only the model object and the thresholds
change. Files expected beside this one (from /content/ar/final.zip of the final run):

  final_<winner>_0.json   the booster (XGBoost JSON)
  freeze.json             thresholds chosen on 1-15 Nov 2024: models -> <winner> -> levels -> day / week / month
                          -> {th, k}; P -> "5" / "20" -> {th} (alarm events per day in the 8 districts)

Use:
    from ar_live import Winner
    w = Winner()                         # loads the booster and the thresholds
    z = w.predict(X, raw_score=True)     # same call as the LightGBM boosters of score_live.py
    w.levels["week"]                     # {"th": ..., "k": ...} in the units of z (log-odds)

Notes for the product:
- The score scale differs from the frozen LightGBM model: thresholds must come from freeze.json, not frozen.json.
- Like every threshold of this work they were set on 2024 data; on the live feed keep the label-free budget
  tracker of ../arxiv-inputs/handover.md and re-set the thresholds on live scores.
- Research use only (the training data, XTraffic, is CC BY-NC 4.0).
"""
import glob
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


class Winner:
    def __init__(self, folder=HERE, name=None):
        import xgboost as xgb
        fz = json.load(open(os.path.join(folder, "freeze.json"), encoding="utf-8"))
        names = [n for n in fz["models"] if n != "e01_bar"] or list(fz["models"])
        self.name = name or names[0]
        paths = sorted(glob.glob(os.path.join(folder, f"final_{self.name}_*.json")))
        if len(paths) != 1:
            raise RuntimeError(f"expected one booster file for {self.name}, found {len(paths)}")
        self.b = xgb.Booster()
        self.b.load_model(paths[0])
        self.levels = fz["models"][self.name]["levels"]
        self.events = {k: v["th"] for k, v in fz["models"][self.name]["P"].items()}
        self.frozen_at, self.eval_sha = fz.get("written"), fz.get("sha")

    def num_feature(self):
        return self.b.num_features()

    def predict(self, X, raw_score=True, num_threads=None):
        if num_threads:
            self.b.set_param({"nthread": int(num_threads)})
        z = self.b.inplace_predict(np.asarray(X, np.float32), predict_type="margin")
        return z if raw_score else 1.0 / (1.0 + np.exp(-z))


if __name__ == "__main__":                       # self-check: the booster loads and scores a row of missing values
    w = Winner()
    print(w.name, "inputs", w.num_feature(), "levels", w.levels, "score of an empty row",
          float(w.predict(np.full((1, w.num_feature()), np.nan, np.float32))[0]))
