"""The refitted model (REFIT of plan.md) as the product's default, after measure.py showed it better at equal rate.

  python newdefault.py measure     thresholds without labels (same share of flagged steps as the previous model on
                                   1-14 Dec 2026), the hold-out numbers at them, the confirmed tier -> newdefault.json
  python newdefault.py bundle      copy the model into roadwatch/model, keep the previous manifest as manifest_r2.json,
                                   write the new manifest.json
  python newdefault.py fixture     scores of the research live scorer with the new model on the saved live files
                                   -> roadwatch/tests/fixtures/equality/expected_r3.npz
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

for _k in ("OMP_NUM_THREADS", "NUMBA_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "3")
HERE = os.path.dirname(os.path.abspath(__file__))
RW = "../.."
RESEARCH = "../2026-crash-reports"
NAME = "model_r3_noD_big_030405060708101112"
LEVELS = ("day", "week", "month")
SIX = (3, 5, 6, 8, 10, 11)
sys.dont_write_bytecode = True


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def measure():
    sys.path.insert(0, RESEARCH)
    import numpy as np
    import c26
    import hp26
    from c26 import LEAD
    from ev26 import Ev, op_summary
    import measure as ms
    old = json.load(open(os.path.join(RW, "model", "manifest_r2.json" if os.path.exists(os.path.join(RW, "model", "manifest_r2.json"))
                                      else "manifest.json"), encoding="utf-8"))
    assert old["name"] == "model_r2_noD_030405060708101112"
    old_th = {t["name"]: t["min_score"] for t in old["tiers"]}
    conf = [t for t in old["tiers"] if t["name"] == "confirmed"][0]
    rule = {"n": None, "v": conf["confirm"]["speed_ratio_max"], "d": None, "s": conf["confirm"]["occupancy_step"]}
    out = {"built_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "previous_thresholds": old_th, "sets": {}}
    th_new = None
    for key, dists in (("nine", c26.DISTRICTS), ("six", SIX)):
        ev = Ev("test", dists)
        load = lambda n: np.ascontiguousarray(ms.scores(n, ev.i0 - LEAD, ev.i1)[:, ev.cidx])
        cur, new = load("CUR"), load("REFIT")
        if th_new is None:                                  # thresholds: on the nine districts, without labels
            a, b = cur[LEAD:], new[LEAD:]
            assert (np.isfinite(a) == np.isfinite(b)).all(), "both models must score the same station-steps"
            desc = np.sort(b[np.isfinite(b)])[::-1]
            n_scored = len(desc)
            th_new, shares = {}, {}
            for lv, th in old_th.items():
                k = int((a >= th).sum())                    # steps the previous model flags at its threshold
                th_new[lv] = float(desc[k - 1])             # the new model flags the same number
                shares[lv] = k / n_scored
            out.update({"thresholds": th_new, "flagged_share": shares, "scored_steps": n_scored})
        e = {"collisions_in_range": ev.nC, "collisions_near": ev.n_near, "districts": list(dists), "levels": {}}
        diffs = []
        for lv in LEVELS:
            r0 = ev.evaluate(cur, old_th[lv], 1, detail=True)
            r1 = ev.evaluate(new, th_new[lv], 1, detail=True)
            o0, o1 = op_summary(ev, r0), op_summary(ev, r1)
            d = r1["det"].astype(float) - r0["det"]
            diffs.append(d)
            m, cd, cs, _ = ev.boot(d)
            e["levels"][lv] = {"new": o1, "previous": o0, "diff": m, "diff_ci_day": list(cd), "diff_ci_station": list(cs)}
        m, cd, cs, _ = ev.boot(np.mean(diffs, 0))
        e["M_diff"] = {"diff": m, "ci_day": list(cd), "ci_station": list(cs)}
        hp = hp26.HP("test", list(dists))
        e["confirmed"] = {"previous": hp.apply(cur, {"th": old_th["confirmed"], "k": 1, "rule": rule}, old_th),
                          "new": hp.apply(new, {"th": th_new["confirmed"], "k": 1, "rule": rule}, th_new)}
        out["sets"][key] = e
        print(key, {lv: (round(e["levels"][lv]["new"]["share"], 4), round(e["levels"][lv]["new"]["fa_rate"], 4),
                         round(e["levels"][lv]["diff"], 4)) for lv in LEVELS},
              "confirmed prev", {k: e["confirmed"]["previous"][k] for k in ("events", "true", "true_wide")},
              "new", {k: e["confirmed"]["new"][k] for k in ("events", "true", "true_wide")}, flush=True)
    c26.write_json(os.path.join(HERE, "newdefault.json"), out)


def bundle():
    r3 = lambda x: round(float(x), 3)
    R = json.load(open(os.path.join(HERE, "newdefault.json"), encoding="utf-8"))
    Mz = json.load(open(os.path.join(HERE, "measure.json"), encoding="utf-8"))
    md = os.path.join(RW, "model")
    mp, keep = os.path.join(md, "manifest.json"), os.path.join(md, "manifest_r2.json")
    old = json.load(open(mp, encoding="utf-8"))
    if old["name"] == "model_r2_noD_030405060708101112":
        shutil.copyfile(mp, keep)                                   # the previous default, byte for byte
    old = json.load(open(keep, encoding="utf-8"))
    dst = os.path.join(md, NAME + ".pkl")
    shutil.copyfile(os.path.join(HERE, "model_REFIT.pkl"), dst)
    six, nine = R["sets"]["six"], R["sets"]["nine"]
    allowed = {"day": 1.0, "week": 0.143, "month": 0.033}

    def levels(e, which="new"):
        out = {}
        for lv in LEVELS:
            o = e["levels"][lv][which]
            out[lv] = {"found": o["detected"], "found_share": r3(o["share"]), "interval": [r3(o["ci"][0]), r3(o["ci"][1])],
                       "false_alarms_per_station_day": r3(o["fa_rate"]), "allowed": allowed[lv], "alarms": o["alarms"],
                       "alarms_matching_a_collision": o["detecting_alarms"], "median_delay_min": int(o["median_delay"]),
                       "no_skill_share": r3(o["base_weeks"])}
        return out

    def versus(e):
        return {**{lv: {"difference": r3(e["levels"][lv]["diff"]), "interval": [r3(v) for v in e["levels"][lv]["diff_ci_day"]],
                        "previous_found_share": r3(e["levels"][lv]["previous"]["share"]),
                        "previous_false_alarms_per_station_day": r3(e["levels"][lv]["previous"]["fa_rate"])} for lv in LEVELS},
                "mean_of_the_three": {"difference": r3(e["M_diff"]["diff"]), "interval": [r3(v) for v in e["M_diff"]["ci_day"]]}}

    def equal_rate(key):
        q = Mz[key]["models"]["REFIT"]
        return {**{lv: {"difference": r3(q["equal_rate"][lv]["diff"]), "interval": [r3(v) for v in q["equal_rate"][lv]["diff_ci_day"]],
                        "found_share": r3(q["equal_rate"][lv]["share"]),
                        "false_alarms_per_station_day": r3(q["equal_rate"][lv]["fa_rate"])} for lv in LEVELS},
                "mean_of_the_three": {"difference": r3(q["M_diff"]["diff"]), "interval": [r3(v) for v in q["M_diff"]["ci_day"]]}}

    def other(key, name):
        q = Mz[key]["models"][name]["M_diff"]
        return {"difference": r3(q["diff"]), "interval": [r3(v) for v in q["ci_day"]]}

    c6, c9 = six["confirmed"]["new"], nine["confirmed"]["new"]
    oc = [t for t in old["tiers"] if t["name"] == "confirmed"][0]
    th = R["thresholds"]
    m = {
        "name": NAME,
        "description": "Gradient boosting (scikit-learn HistGradientBoostingClassifier, 600 trees of up to 63 leaves, learning "
                       "rate 0.05) on speed, flow, occupancy, the station's usual profile and three neighbours up- and "
                       "downstream. No lane inputs, no station identity, no coordinates. The same inputs and model type as the "
                       "previous default (manifest_r2.json), fitted on 30 days instead of 21 and three times larger.",
        "file": NAME + ".pkl",
        "sha256": sha(dst),
        "format": old["format"],
        "requires": old["requires"],
        "stations": old["stations"],
        "training": {
            "fit_period": "2026-11-01 to 2026-11-30",
            "threshold_period": "1 to 14 Dec 2026, without crash labels: each threshold flags the same share of scored "
                                "station-steps as the previous model's threshold did on those days",
            "districts": old["training"]["districts"],
            "labels": old["training"]["labels"],
            "rows": json.load(open(os.path.join(HERE, "fit_info.json")))["rows"],
            "positives": json.load(open(os.path.join(HERE, "fit_info.json")))["positives"],
            "frozen_utc": R["built_utc"],
            "source": ".: plan.md (written before any score), refit.py, measure.py, measure.json, "
                      "newdefault.py, newdefault.json"},
        "sealed_test": {
            "period": "2026-12-01 to 2026-12-14",
            "opened_utc": R["built_utc"].replace(" ", "T") + ":00Z",
            "districts": six["districts"],
            "collisions_in_range": six["collisions_in_range"],
            "collisions_near_a_station": six["collisions_near"],
            "note": "Hold-out of the refit: fourteen days the model was not fitted on, scored once under a rule written "
                    "before (one candidate, no setting chosen on these days). The thresholds were placed on the scores of "
                    "these days without crash labels (same share of flagged steps as the previous model, nine districts). "
                    "The same fourteen days were the previous model's unseen test, so they had been looked at before with "
                    "other models. Intervals: wider of resampling days and resampling stations.",
            "definition": old["sealed_test"]["definition"],
            "levels": levels(six),
            "against_previous_default": {
                "note": "Share of collisions found, this model minus the previous default (manifest_r2.json), paired over "
                        "the same collisions; 95% intervals by resampling the 14 days. 'same_flagged_share' = both at the "
                        "thresholds shipped; 'same_false_alarm_rate' = this model may not exceed the previous model's "
                        "false-alarm rate (the comparison fixed in advance).",
                "same_flagged_share": versus(six), "same_false_alarm_rate": equal_rate("six")},
            "all_nine_districts": {
                "note": "the same days on all nine districts: the set the decision rule named in advance",
                "collisions_in_range": nine["collisions_in_range"],
                "levels": {lv: {k: v for k, v in levels(nine)[lv].items()} for lv in LEVELS},
                "against_previous_default": {"same_flagged_share": versus(nine), "same_false_alarm_rate": equal_rate("nine")}},
            "what_helped": {
                "note": "Mean of the three levels' differences against the previous default at its false-alarm rates, nine "
                        "districts (six districts). More days alone and more size alone did not show a gain; both together did.",
                "30_days_and_larger (this model)": [other("nine", "REFIT"), other("six", "REFIT")],
                "30_days_old_size": [other("nine", "REFIT_DAYS"), other("six", "REFIT_DAYS")],
                "21_days_larger": [other("nine", "BIG21"), other("six", "BIG21")]},
            "previous_default_on_the_same_test": levels(six, "previous")},
        "budget_share": {
            "levels": {lv: round(R["flagged_share"][lv], 10) for lv in ("month", "week", "day")},
            "note": f"Share of scored station-steps at or over each level's threshold on 1-14 Dec 2026, nine districts "
                    f"({R['scored_steps']:,} scored steps): by construction the previous model's share on those days. Used by "
                    "roadwatch/drift.py.",
            "enabled": False,
            "replay": "Not replayed for this model. For the previous model on 1-14 Dec 2026, nine districts, the tracker "
                      "gave " + " / ".join(f"{Mz['nine']['models']['CUR']['tracker'][lv]['fa_rate']:.3f}" for lv in LEVELS)
                      + " false alarms per station per day (daily / weekly / monthly) against "
                      + " / ".join(f"{Mz['nine']['models']['CUR']['frozen'][lv]['fa_rate']:.3f}" for lv in LEVELS)
                      + " with fixed thresholds; on the six test districts "
                      + " / ".join(f"{Mz['six']['models']['CUR']['tracker'][lv]['fa_rate']:.3f}" for lv in LEVELS) + " against "
                      + " / ".join(f"{Mz['six']['models']['CUR']['frozen'][lv]['fa_rate']:.3f}" for lv in LEVELS)
                      + " (allowed 1.000 / 0.143 / 0.033): no clear gain, so it stays off (measure.md; docs/fusion.md)."},
        "tiers": [
            {"name": "confirmed", "label": "Confirmed", "min_score": th["confirmed"], "persist": 1, "confirm": oc["confirm"],
             "note": f"The previous model's strictest level carried over: the score threshold that flags as many steps as its "
                     f"{oc['min_score']:.2f} did, with the same two rules (speed at most 60% of usual, an occupancy step of 0.05 "
                     f"against the next station). The rules were chosen for the previous model on five days of November and "
                     f"were not chosen again. On 1-14 Dec 2026, six districts: {c6['true']} of {c6['events']} events had a "
                     f"recorded collision within 800 m and 30 minutes ({100 * c6['precision']:.0f}%), {c6['true_wide']} of "
                     f"{c6['events']} within 3 km ({100 * c6['precision_wide']:.0f}%), and it found {c6['collisions_found']} of "
                     f"{c6['collisions_in_range']} collisions. Nine districts: {c9['true']} of {c9['events']} ({100 * c9['precision']:.0f}%) "
                     f"and {c9['true_wide']} of {c9['events']} ({100 * c9['precision_wide']:.0f}%). \"Confirmed\" means the "
                     "strictest sensor level, not a verified collision.",
             "test": {"period": "2026-12-01 to 2026-12-14", "districts": six["districts"], "alarms": c6["alarms"],
                      "events": c6["events"], "with_collision_800m": c6["true"], "share_800m": r3(c6["precision"]),
                      "interval_800m": [r3(v) for v in c6["precision_ci"]], "with_collision_3km": c6["true_wide"],
                      "share_3km": r3(c6["precision_wide"]), "interval_3km": [r3(v) for v in c6["precision_wide_ci"]],
                      "collisions_found": c6["collisions_found"], "collisions_in_range": c6["collisions_in_range"],
                      "median_delay_min": int(c6["median_delay"]) if c6["collisions_found"] else None,
                      "nine_districts": {"events": c9["events"], "with_collision_800m": c9["true"],
                                         "share_800m": r3(c9["precision"]), "interval_800m": [r3(v) for v in c9["precision_ci"]],
                                         "with_collision_3km": c9["true_wide"], "share_3km": r3(c9["precision_wide"]),
                                         "collisions_found": c9["collisions_found"],
                                         "collisions_in_range": c9["collisions_in_range"]}}},
            *[{"name": lv, "label": {"day": "Daily level", "week": "Weekly level", "month": "Monthly level"}[lv],
               "min_score": th[lv], "persist": 1, "allowed_false_alarms_per_station_day": allowed[lv]}
              for lv in ("month", "week", "day")]],
    }
    with open(mp + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(m, indent=1))
    os.replace(mp + ".tmp", mp)
    print("written", mp, "model sha256", m["sha256"])


RUN = r"""
import os, sys
sys.path.insert(0, os.environ["RW_RESEARCH"])
import score_live
_read = score_live.read_json
def read_json(p):
    o = _read(p)
    if os.path.basename(p) == "frozen2.json":
        o["new"]["model_file"] = os.environ["RW_MODEL"]      # an absolute path: os.path.join(WORK, it) is the path itself
        o["high_precision"] = None                           # scores only; the tiers are the product's business
    return o
score_live.read_json = read_json
score_live.STATE = os.path.join(os.environ["RW_TMP"], "live_state")
score_live.ALARMS = os.path.join(os.environ["RW_TMP"], "alarms.jsonl")
score_live.LIVE = os.environ["RW_TMP"]
os.makedirs(score_live.STATE, exist_ok=True)
score_live._update()
"""


def fixture():
    import numpy as np
    fx = os.path.join(RW, "tests", "fixtures", "equality")
    with np.load(os.path.join(fx, "expected.npz")) as f:
        z = {k: f[k] for k in f.files}
    S_ids = np.loadtxt(os.path.join(RW, "model", "stations.csv"), delimiter=",", skiprows=1, usecols=0, dtype=np.int64)
    col = {int(s): i for i, s in enumerate(S_ids)}
    own = np.array([col[int(s)] for s in z["own_ids"]])
    r0, n = int(z["row0"]), len(z["scores"])
    with tempfile.TemporaryDirectory(prefix="rw_fx_", ignore_cleanup_errors=True) as tmp:
        shutil.copytree(os.path.join(fx, "live"), os.path.join(tmp, "data"))
        for model, check in ((os.path.join(RESEARCH, "work", "model_r2_noD_030405060708101112.pkl"), True),
                             (os.path.join(HERE, "model_REFIT.pkl"), False)):
            shutil.rmtree(os.path.join(tmp, "live_state"), ignore_errors=True)
            env = dict(os.environ, RW_RESEARCH=RESEARCH, RW_TMP=tmp, RW_MODEL=model.replace("\\", "/"),
                       PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8", NUMBA_NUM_THREADS="2", OMP_NUM_THREADS="2")
            subprocess.run([sys.executable, "-c", RUN], check=True, env=env, cwd=tmp)
            sc = np.load(os.path.join(tmp, "live_state", f"score_{z['date']}.npy"))[r0:r0 + n][:, own]
            if check:                                       # the patched run reproduces the saved case of the old model
                a, b = np.isfinite(sc), np.isfinite(z["scores"])
                assert (a == b).all() and float(np.abs(sc[a] - z["scores"][a]).max()) == 0.0
                print("patched research run reproduces expected.npz:", int(a.sum()), "scores, difference 0")
            else:
                np.savez_compressed(os.path.join(fx, "expected_r3.npz"), scores=sc)
                print("expected_r3.npz:", int(np.isfinite(sc).sum()), "scores")


if __name__ == "__main__":
    {"measure": measure, "bundle": bundle, "fixture": fixture}[sys.argv[1]]()
