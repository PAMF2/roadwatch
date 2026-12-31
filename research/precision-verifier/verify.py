"""Second-stage verifier of the freeway incident detector: verify(event_features) -> score.

A candidate step = a station and a 5-minute step whose first-stage score (DetectorXT's booster GB) is >= 1.0.
The verifier re-scores it from the shape of the event over the corridor, the station's history at this clock
and the health of the sensor. Fire when the score is at or above the threshold of the wanted precision
(`thresholds(head)`, frozen on November 2024 in frozen.json); then merge fires as the event definition says.

    from verify import verify, thresholds, decide, NAMES
    s = verify({"gb0": 3.1, "v0": 22.0, ...})            # one candidate step, missing inputs = NaN
    s = verify(X)                                         # array (n, len(NAMES)), columns in NAMES order
    decide(s, head="a", target=80)                        # True where the alert may go out
    verify(X, head="ad", variant="nc")                    # the other frozen variant

Heads: "a" = any incident logged within 3 km, 30 min before to 60 after; "b" = a collision, same window;
"ad" = (a) or an incident up to 10 km downstream of the head of the queue, 120 min before to 60 after.
The inputs are built by `features_block` in 05_features.py (one definition for training and live use);
their meaning is listed in handover.md. Self-check: python verify.py"""
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
FROZEN = json.load(open(os.path.join(ROOT, "frozen.json"), encoding="utf-8"))
NAMES = FROZEN["all_inputs"]                                  # order of the columns built by features_block
MAIN = FROZEN["main"]                                         # 'ctx' = all inputs, 'nc' = no clock / place inputs
CANDIDATE_CUT = FROZEN["candidate_cut"]
_models = {}


def inputs(variant=None):
    """Names of the inputs a variant uses (a subset of NAMES, in order)."""
    return FROZEN["variants"][variant or MAIN]["inputs"]


def _booster(head, variant):
    if (head, variant) not in _models:
        try:
            import lightgbm as lgb
        except ImportError:                                   # this machine: the copy DetectorXT installed
            sys.path.insert(0, "../2024-dispatch-log/pylib")
            import lightgbm as lgb
        _models[head, variant] = lgb.Booster(model_file=os.path.join(ROOT, FROZEN["variants"][variant]["heads"][head]["file"]))
    return _models[head, variant]


def as_matrix(event_features):
    """dict, list of dicts or array -> float32 (n, len(NAMES)); inputs not given are NaN."""
    if isinstance(event_features, dict):
        event_features = [event_features]
    if isinstance(event_features, (list, tuple)) and event_features and isinstance(event_features[0], dict):
        X = np.full((len(event_features), len(NAMES)), np.nan, np.float32)
        col = {n: j for j, n in enumerate(NAMES)}
        for i, d in enumerate(event_features):
            for k, v in d.items():
                if k in col and v is not None:
                    X[i, col[k]] = v
        return X
    X = np.atleast_2d(np.asarray(event_features, np.float32))
    assert X.shape[1] >= len(NAMES), f"need {len(NAMES)} inputs in NAMES order"
    return X[:, :len(NAMES)]


def verify(event_features, head="a", variant=None):
    """Raw score (log-odds on candidate steps) of each row; a float for a single dict."""
    variant = variant or MAIN
    X = as_matrix(event_features)
    col = {n: j for j, n in enumerate(NAMES)}
    X = X[:, [col[n] for n in inputs(variant)]]
    s = _booster(head, variant).predict(X, raw_score=True, num_threads=2)
    return float(s[0]) if isinstance(event_features, dict) else s


def thresholds(head="a", variant=None):
    """{target precision in percent: (threshold, reached on November)}."""
    return {int(k): (v["th"], v["reached_on_november"]) for k, v in FROZEN["variants"][variant or MAIN]["thresholds"][head].items()}


def decide(score, head="a", target=80, variant=None):
    return np.asarray(score) >= thresholds(head, variant)[target][0]


if __name__ == "__main__":
    W = os.path.join(ROOT, "work")
    X = np.load(os.path.join(W, "X_val.npy"), mmap_mode="r")
    ref = np.load(os.path.join(W, "final_score_val.npy"), mmap_mode="r")
    rows = np.linspace(0, len(X) - 1, 2000).astype(int)
    s = verify(np.asarray(X[rows]))
    one = verify({n: float(X[rows[7], j]) for j, n in enumerate(NAMES)})
    print("inputs", len(NAMES), "| largest difference from the stored November scores", float(np.abs(s - ref[rows]).max()),
          "| dict call agrees", abs(one - float(s[7])) < 1e-5)
    for h in FROZEN["variants"][MAIN]["heads"]:
        print("variant", MAIN, "head", h, {k: (round(t, 3), "reached" if r else "not reached on November") for k, (t, r) in thresholds(h).items()})
