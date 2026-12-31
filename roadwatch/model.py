"""The model bundle in `model/`: manifest, model file, station table; scoring and the alarm tiers.

`model/manifest.json` names the model file and its sha256, the station table, the tiers and the sealed-test
numbers shown on the page. Swapping the model is a file copy plus a new manifest (see `adopt` below or the README).
The model file is a Python pickle: it is loaded only when its sha256 equals the one in the manifest.
Other models are kept beside it as `model/manifest_<NAME>.json` and chosen with `python run.py --model NAME`
(`common.manifest_file`). A manifest with `"inputs": "xt127"` names an XGBoost booster in JSON (no pickle) that
reads the inputs of `features_xt.py`; it needs the `xgboost` package and is for research use only (README).

A tier is a named rule set applied to the scores, strictest first in the manifest:
  min_score         score of the station at this step must be at least this
  persist           N = on N consecutive steps; "K of N" = on at least K of the last N steps      (default 1)
A step that passes is flagged. An alarm is the first flagged step of a run; a run ends after 30 minutes without
a flag. A tier may also ask for confirmation at that first step (`confirm`); a run whose start is not confirmed
gives no alarm. Every confirmation rule is optional, a missing value fails the rule that needs it:
  neighbour_score   the first station up- or downstream had a score at least this ...
  neighbour_steps   ... on one of the last this-many steps                                         (default 3)
  neighbours        ... and so did at least this many of the two                                   (default 1)
  speed_ratio_max   speed now at most this share of the usual speed (0.6 = at least 40% under usual)
  speed_fall_mph    speed fell at least this many mph from its highest of the 3 steps before
  occupancy_step    occupancy minus downstream occupancy, or upstream occupancy minus own, at least this
These are the rules of the research study's high-precision level (`hp26.py` there), with the same arithmetic.

  python -m roadwatch.model                  check the bundle and print a summary
  python -m roadwatch.model --adopt FROZEN_JSON --pkl MODEL.pkl [--key new]
                                             copy a research model in and rewrite the manifest's model and tiers
"""
import argparse
import hashlib
import os
import pickle
import shutil

import numpy as np
import pandas as pd

from . import features
from .common import MODEL_DIR, QUIET, manifest_file, read_json, write_json


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load_stations(model_dir=MODEL_DIR, manifest=None):
    """Station table of the bundle: one row per mainline station; the row number is the column of every array.
    dn1..up3 are the row numbers of the next stations down- and upstream (-1 = none)."""
    manifest = manifest or read_json(manifest_file(model_dir))
    S = pd.read_csv(os.path.join(model_dir, manifest["stations"]["file"]))
    S["name"] = S["name"].fillna("").astype(str)
    S["dir"] = S["dir"].astype(str)
    return S


class Model:
    """A loaded bundle. `score` gives the model's decision value for rows of a features.Block."""

    def __init__(self, model_dir=MODEL_DIR):
        self.dir = model_dir
        m = self.manifest = read_json(manifest_file(model_dir))
        if m is None:
            raise SystemExit(f"no {os.path.basename(manifest_file(model_dir))} in {model_dir}")
        for part in (m, m["stations"]):
            p = os.path.join(model_dir, part["file"])
            if not os.path.exists(p):
                raise SystemExit(f"{p} is missing; {part.get('obtain', 'see the README')}")
            got = sha256(p)
            if got != part["sha256"]:
                raise SystemExit(f"{p}: sha256 is {got}, the manifest says {part['sha256']}; not loaded")
        self.stations = load_stations(model_dir, m)
        self.tiers = [dict(t) for t in m["tiers"]]
        self.name = m["name"]
        self.kind = m.get("inputs", "f26")
        if self.kind == "xt127":
            from . import features_xt
            try:
                import xgboost
            except ImportError:
                raise SystemExit(f"model {self.name} needs the xgboost package: pip install -r requirements-xt203.txt") from None
            self.gb = xgboost.Booster()
            self.gb.load_model(os.path.join(model_dir, m["file"]))
            self.gb.set_param({"nthread": int(os.environ.get("OMP_NUM_THREADS", "2"))})
            self.inputs = features_xt.names()
            if self.gb.num_features() != len(self.inputs):
                raise SystemExit(f"{m['file']} reads {self.gb.num_features()} inputs, not {len(self.inputs)}")
            self.xt_neighbours = features_xt.neighbours(self.stations)
            return
        with open(os.path.join(model_dir, m["file"]), "rb") as f:
            M = pickle.load(f)
        self.gb = M["model"]
        used = set(M["inputs"])
        order = [n for n in M.get("all_inputs", M["inputs"]) if n in used]     # column order of the fit
        missing = [n for n in order if n[:2] not in ("A_", "B_", "C_", "E_", "F_")]
        if missing:
            raise SystemExit(f"the model wants inputs the live feed cannot give (for example {missing[0]}); "
                             "only groups A, B, C, E, F exist live")
        self.inputs = order
        self._pick = None

    def predict(self, X):
        """Decision values of the booster (`"inputs": "xt127"`) for rows of `features_xt.build`."""
        return self.gb.inplace_predict(X, predict_type="margin")

    def score(self, B, ti, si):
        X, names = features.build(B, ti, si)
        if self._pick is None:
            pos = {n: i for i, n in enumerate(names)}
            self._pick = np.array([pos[n] for n in self.inputs])
        return self.gb.decision_function(X[:, self._pick])


def _persist(tier):
    k = tier.get("persist", 1)
    if isinstance(k, str):
        k, n = (int(x) for x in k.split(" of "))
        return k, n
    return int(k), int(k)


def lookback(tier):
    """Steps before the first new step that the tier's rules read."""
    return max(_persist(tier)[1], int((tier.get("confirm") or {}).get("neighbour_steps", 3)), 3)


def _rolling_sum(F, n):
    c = np.cumsum(F, axis=0, dtype=np.int32)
    w = c.copy()
    w[n:] -= c[:-n]
    return w


def _lagged(A, lag):
    """A moved down by `lag` rows (row t holds the value of step t - lag); the first rows are NaN."""
    out = np.full(A.shape, np.nan, np.float32)
    out[lag:] = A[:A.shape[0] - lag]
    return out


def _cols(A, j):
    """Columns j of A as float32, NaN where j < 0 (no such station)."""
    out = A[:, np.maximum(j, 0)].astype(np.float32)
    out[:, j < 0] = np.nan
    return out


def tier_alarms(tier, Sc, own, up1, dn1, V, U, O):
    """Alarm starts [T, len(own)] of a tier. Sc: scores [T, all stations] (NaN = not scored, never flags);
    own: columns judged; up1, dn1: columns of their first neighbours (-1 = none); V, O: speed and occupancy
    [T, all stations], NaN where the station is not measuring; U: usual speed [T, all stations]."""
    k, n = _persist(tier)
    F = Sc[:, own] >= tier["min_score"]
    if n > 1:
        F = _rolling_sum(F, n) >= k
    on = onsets(F)
    rule = tier.get("confirm") or {}
    if not rule or not on.any():
        return on
    with np.errstate(invalid="ignore"):
        v0 = V[:, own]
        if rule.get("neighbour_score") is not None:
            agree = np.zeros(on.shape, np.int32)
            for j in (up1, dn1):
                A = _cols(Sc, j) >= rule["neighbour_score"]
                agree += _rolling_sum(A, int(rule.get("neighbour_steps", 3))) > 0
            on &= agree >= int(rule.get("neighbours", 1))
        if rule.get("speed_ratio_max") is not None:
            on &= v0 / U[:, own] <= rule["speed_ratio_max"]
        if rule.get("speed_fall_mph") is not None:
            before = np.fmax(np.fmax(_lagged(v0, 1), _lagged(v0, 2)), _lagged(v0, 3))
            on &= before - v0 >= rule["speed_fall_mph"]
        if rule.get("occupancy_step") is not None:
            o0 = O[:, own]
            on &= (o0 - _cols(O, dn1) >= rule["occupancy_step"]) | (_cols(O, up1) - o0 >= rule["occupancy_step"])
    return on


def onsets(F):
    """First flagged step of each run; a run ends after QUIET steps without a flag."""
    c = np.cumsum(F, axis=0, dtype=np.int32)
    c = np.vstack([np.zeros((1, F.shape[1]), np.int32), c])
    prev = c[:-1].copy()
    prev[QUIET:] -= c[:-1 - QUIET]
    return F & (prev == 0)


def confirmed_tier(hp):
    """The confirmed tier from the research key `high_precision`: its strictest level that has a frozen setting
    (p90, then p80, p70, p50), or None. The validation counts are carried along, named as what they are."""
    if not hp:
        return None
    for name in sorted(hp.get("levels", {}), reverse=True):
        s = hp["levels"][name].get("with_rules") or hp["levels"][name].get("score_only")
        if not s:
            continue
        r = s.get("rule") or {}
        confirm = {"neighbour_score": hp["level_thresholds"][r["n"]] if r.get("n") else None,
                   "speed_ratio_max": r.get("v"), "speed_fall_mph": r.get("d"), "occupancy_step": r.get("s")}
        return {"name": "confirmed", "label": "Confirmed", "min_score": s["th"], "persist": s.get("k", 1),
                "confirm": {k: v for k, v in confirm.items() if v is not None},
                "target_precision": int(name[1:]) / 100.0,
                "validation": {"days": hp.get("set_on"), "events": s.get("val_events"),
                               "with_collision_800m": s.get("val_true"),
                               "with_collision_3km": round(s["val_precision_wide"] * s["val_events"])
                               if s.get("val_precision_wide") is not None and s.get("val_events") else None}}
    return None


def adopt(frozen_json, pkl, key="new", model_dir=MODEL_DIR):
    """Copy a research model file into the bundle and rewrite the manifest's model entry and tiers from the
    research file (`frozen.json` / `frozen2.json`): levels day / week / month under `key`, and the confirmed tier
    from `high_precision` when that key names the same model file. Training and test entries are emptied: they
    belong to the old model and must be entered again from the new model's own records."""
    fz = read_json(frozen_json)
    e = fz[key]
    mp = manifest_file(model_dir)
    m = read_json(mp)
    dst = os.path.join(model_dir, os.path.basename(pkl))
    if os.path.abspath(pkl) != os.path.abspath(dst):
        shutil.copyfile(pkl, dst)
    if sha256(dst) != e["model_sha256"]:
        raise SystemExit(f"{dst} is not the file named in {frozen_json} (sha256 differs)")
    old = {t["name"]: t for t in m["tiers"]}
    hp = fz.get("high_precision")
    conf = confirmed_tier(hp if hp and hp.get("model_file") == e["model_file"] else None)
    tiers = [conf] if conf else []
    for lv in ("month", "week", "day"):
        t = {"name": lv, "label": old.get(lv, {}).get("label", lv), "min_score": e["levels"][lv]["th"],
             "persist": e["levels"][lv].get("k", 1)}
        if "allowed_false_alarms_per_station_day" in old.get(lv, {}):
            t["allowed_false_alarms_per_station_day"] = old[lv]["allowed_false_alarms_per_station_day"]
        tiers.append(t)
    m.update({"name": os.path.splitext(os.path.basename(pkl))[0], "file": os.path.basename(pkl),
              "sha256": sha256(dst), "tiers": tiers,
              "training": {"districts": fz.get("districts"), "frozen_utc": fz.get("frozen_utc"),
                           "threshold_period": fz.get("threshold_days"), "note": "enter the fit period"},
              "sealed_test": {"note": "not entered yet for this model"}})
    write_json(mp, m)
    return m


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--adopt", metavar="FROZEN_JSON")
    ap.add_argument("--pkl")
    ap.add_argument("--key", default="new")
    a = ap.parse_args()
    if a.adopt:
        adopt(a.adopt, a.pkl, a.key)
    M = Model()
    print(f"model {M.name}: {len(M.inputs)} inputs, {len(M.stations)} stations, sha256 ok")
    for t in M.tiers:
        print("  tier", {k: v for k, v in t.items() if k not in ("label", "note")})


if __name__ == "__main__":
    main()
