"""Writes the opt-in bundle of the research booster into ../../model/ from the records:
  measure.json (this folder), ../autoresearch-loop/product/freeze.json and sealed.json.

  python make_bundle.py manifest      model/manifest_xt203.json (the booster and stations_xt.csv are already copied)
  python make_bundle.py fixture       tests/fixtures/xt/live_expected.npz: research-code scores of the saved live files
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RW = "../.."
AR = "../autoresearch-loop/product"
sys.dont_write_bytecode = True
LEVELS = ("day", "week", "month")


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def r3(x):
    return round(float(x), 3)


def manifest():
    R = json.load(open(os.path.join(HERE, "measure.json"), encoding="utf-8"))
    fz = json.load(open(os.path.join(AR, "freeze.json"), encoding="utf-8"))
    sj = json.load(open(os.path.join(AR, "sealed.json"), encoding="utf-8"))
    sealed = sj["sealed"]
    f = fz["models"]["e51_days203_big"]
    nine, six = R["nine"], R["six"]
    xt9, xt6, cur9, cur6 = nine["models"]["XT"], six["models"]["XT"], nine["models"]["CUR"], six["models"]["CUR"]

    def lv(q, extra=()):
        return {l: {"found": q[l]["found"], "found_share": r3(q[l]["share"]), "interval": [r3(q[l]["ci_day"][0]), r3(q[l]["ci_day"][1])],
                    "false_alarms_per_station_day": r3(q[l]["fa_rate"]), "alarms": q[l]["alarms"],
                    "alarms_matching_a_collision": q[l]["alarms_detecting"],
                    **{k: (r3(q[l][k]) if not isinstance(q[l][k], list) else [r3(v) for v in q[l][k]]) for k in extra}}
                for l in LEVELS}

    def block(r, xt, cur):
        p = r["pairs"]["XT minus REFIT"]
        return {"districts": r["districts"], "collisions_in_range": r["collisions_in_range"],
                "reference_model_r2_at_its_thresholds": lv(cur["frozen"]),
                "this_model_at_the_same_false_alarm_rates": {
                    **lv(xt["equal_rate"], ("diff", "diff_ci_day")),
                    "mean_difference_of_the_three_levels": r3(xt["M_diff"]["diff"]),
                    "mean_difference_interval": [r3(v) for v in xt["M_diff"]["ci_day"]]},
                "this_model_minus_the_default_model_at_those_rates": {
                    **{l: {"difference": r3(p[l]["diff"]), "interval": [r3(v) for v in p[l]["ci_day"]]} for l in LEVELS},
                    "mean_of_the_three": {"difference": r3(p["M_diff"]["diff"]), "interval": [r3(v) for v in p["M_diff"]["ci_day"]]}},
                "this_model_at_the_thresholds_shipped_here": lv(xt["freeze_json"])}

    s5, c5 = xt9["strict"]["5"], xt9["strict_cur_same_alarms"]["5"]
    allowed = {"day": 1.0, "week": 0.143, "month": 0.033}
    labels = {"day": "Daily level", "week": "Weekly level", "month": "Monthly level"}
    m = {
        "name": "xt203_e51_days203_big",
        "description": "Research booster (XGBoost, 900 trees of up to 127 leaves) trained on 203 days of the XTraffic 2024 "
                       "dataset. 127 inputs: 60 minutes of the station's speed, occupancy and flow, 30 minutes of the first "
                       "station up- and downstream, the second ones, the clock, differences from a usual value (same weekday "
                       "of the 6 weeks before). No station identity, no coordinates. Opt-in: python run.py --model xt203.",
        "default": False,
        "inputs": "xt127",
        "file": "xt203_e51_days203_big.json",
        "sha256": sha(os.path.join(RW, "model", "xt203_e51_days203_big.json")),
        "format": "XGBoost booster saved as JSON (no pickle); read by roadwatch/features_xt.py + xgboost",
        "obtain": "the file is the research study's final_e51_days203_big_0.json (same sha256); it is not in the public "
                  "repository because of its licence, see the README",
        "requires": {"python": "3.11", "xgboost": "3.2.0", "numpy": "2.4.6"},
        "licence": {
            "training_data": "XTraffic (Kaggle gpxlcj/xtraffic), CC BY-NC 4.0",
            "commercial_use": False,
            "use": "Research and other non-commercial use only, with credit to the XTraffic authors. Do not use this "
                   "model, or alarms made with it, in a paid product or service.",
            "why_not_default": "The code of this repository is under the Apache License 2.0, which allows commercial use. "
                               "A model fitted on non-commercial data cannot be offered under those terms, so it is never "
                               "the default and is loaded only when asked for by name. (Whether a licence on data binds a "
                               "model fitted on it is not settled; this is the careful reading, not legal advice.)"},
        "stations": {
            "file": "stations_xt.csv", "sha256": sha(os.path.join(RW, "model", "stations_xt.csv")),
            "note": "stations.csv plus x_up1, x_dn1, x_up2, x_dn2: the row numbers of the first and second station up- and "
                    "downstream by the booster's own rule (next stations that measured on at least half of 1-21 Nov 2026; "
                    "none when further than 3 miles for the first or 6 for the second)."},
        "training": {
            "fit_period": "203 days of 2024, XTraffic dataset (8,601 mainline sensors)",
            "threshold_period": "1 to 15 November 2024",
            "districts": [3, 4, 5, 6, 7, 8, 10, 12],
            "labels": "California Highway Patrol dispatch log of 2024 as shipped with XTraffic: collisions within 800 m of a "
                      "sensor on the same route and direction",
            "frozen": fz["written"] + " (machine time of the research run)",
            "source": "../autoresearch-loop: results.md, product/freeze.json, product/sealed.json"},
        "research_test_2024": {
            "period": "February 2024, opened once (" + sj["opened"] + ", machine time of the research run)",
            "collisions_in_range": sealed["e51_days203_big"]["n"],
            "definition": "another yardstick than the 2026 numbers: dispatch log instead of crash reports, found = an alarm "
                          "from 15 minutes before to 30 minutes after the logged minute; thresholds set on 1-15 Nov 2024",
            "this_model": {l: {"found_share": round(sealed["e51_days203_big"]["share"][l] / 100, 4),
                               "interval": [round(v / 100, 4) for v in sealed["e51_days203_big"]["ci"][l]],
                               "false_alarms_per_station_day": sealed["e51_days203_big"]["fa"][l]} for l in LEVELS},
            "booster_on_40_days": {l: {"found_share": round(sealed["e01_bar"]["share"][l] / 100, 4),
                                       "interval": [round(v / 100, 4) for v in sealed["e01_bar"]["ci"][l]],
                                       "false_alarms_per_station_day": sealed["e01_bar"]["fa"][l]} for l in LEVELS},
            "mean_gain_over_the_40_day_booster_points": sealed["e51_days203_big"]["dM"],
            "mean_gain_interval": sealed["e51_days203_big"]["dM_ci"],
            "stack_with_corridor_network": {
                "integrated": False,
                "note": "The study's rule named the stack of a booster and a corridor network its winner on the search days. "
                        "On the sealed month it was worse than the 40-day booster on the mean of the three levels and is not "
                        "part of roadwatch.",
                "mean_difference_points": sealed["e43_stack_203d"]["dM"], "interval": sealed["e43_stack_203d"]["dM_ci"],
                "found_share": {l: round(sealed["e43_stack_203d"]["share"][l] / 100, 4) for l in LEVELS},
                "false_alarms_per_station_day": sealed["e43_stack_203d"]["fa"]}},
        "holdout_2026": {
            "period": "2026-12-01 to 2026-12-14",
            "built_utc": R["built_utc"],
            "source": ".: plan.md (written first), measure.py, measure.json, measure.md",
            "definition": "the default model's yardstick: crash reports (CCRS); found = an alarm on a measuring station within "
                          "800 m, same route, from 5 minutes before to 30 minutes after the recorded time; false alarm = no "
                          "recorded collision within 3 km and 90 minutes; rate per measuring station per day; intervals by "
                          "resampling the 14 days. Every model runs at the false-alarm rates that the reference model "
                          "(manifest_r2.json, the default until 2026-12-31) obtained at its thresholds; 'diff' = share of "
                          "collisions found, this model minus the reference",
            "verdict": "Not better on 2026 data than the 2026 models: against the reference it finds fewer collisions at the "
                       "daily level and shows no clear difference at the weekly and monthly levels; against the present "
                       "default it is behind on the mean of the three levels. It is offered for research only.",
            "nine_districts": block(nine, xt9, cur9),
            "six_districts_of_the_default_models_test": block(six, xt6, cur6)},
        "budget_share": {
            "levels": {l: round(xt9["freeze_json"][l]["raw_share"], 10) for l in ("month", "week", "day")},
            "note": "Share of scored station-steps at or over each level's threshold on 1-14 Dec 2026, nine districts "
                    "(measure.json). Used by roadwatch/drift.py when enabled.",
            "enabled": False,
            "replay": "1-14 Dec 2026, nine districts, with the reference model's shares (manifest_r2.json) and the 7 days before as history: "
                      + " / ".join(f"{xt9['tracker'][l]['fa_rate']:.3f}" for l in LEVELS) + " false alarms per station per day "
                      "(daily / weekly / monthly) against " + " / ".join(f"{xt9['freeze_json'][l]['fa_rate']:.3f}" for l in LEVELS)
                      + " with the fixed thresholds; allowed 1.000 / 0.143 / 0.033. The fixed thresholds are nearer at the "
                      "weekly and monthly levels, so the tracker is off (measure.md)."},
        "tiers": [
            {"name": "confirmed", "label": "Strictest level", "min_score": f["P"]["5"]["th"], "persist": 1,
             "note": "Score only, no confirmation rules: the threshold that gave about 5 alarm events a day on 1-15 Nov "
                     f"2024. On 1-14 Dec 2026 (nine districts) it raised {s5['alarms']} alarms, {s5['alarms_detecting']} of them "
                     f"({100 * s5['alarms_detecting'] / s5['alarms']:.0f}%, interval {100 * s5['alarm_precision_ci'][0]:.0f} to "
                     f"{100 * s5['alarm_precision_ci'][1]:.0f}%) with a recorded collision within 800 m, and found {s5['found']} of "
                     f"{nine['collisions_in_range']} collisions. The reference model (manifest_r2.json) at a threshold with as many alarms: "
                     f"{c5['alarms_detecting']} of {c5['alarms']}. \"Confirmed\" on the page means this strictest level, not a "
                     "verified collision.",
             "holdout_2026": {"alarms": s5["alarms"], "alarms_matching_a_collision_800m": s5["alarms_detecting"],
                              "share": r3(s5["alarms_detecting"] / s5["alarms"]),
                              "interval": [r3(v) for v in s5["alarm_precision_ci"]],
                              "collisions_found": s5["found"], "collisions_in_range": nine["collisions_in_range"]}},
            *[{"name": l, "label": labels[l], "min_score": f["levels"][l]["th"], "persist": f["levels"][l]["k"],
               "allowed_false_alarms_per_station_day": allowed[l]} for l in ("month", "week", "day")]],
    }
    p = os.path.join(RW, "model", "manifest_xt203.json")
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(m, indent=1))
    print("written", p)


def fixture():
    """Scores of the saved live files (tests/fixtures/equality) by the research code path: the product only
    parses the files; inputs by common.features of the XTraffic study, neighbours by its chain, the raw booster."""
    os.environ["ROADWATCH_MANIFEST"] = "xt203"
    sys.path.insert(0, os.path.join(HERE, "pylib"))
    sys.path.insert(0, RW)
    sys.path.insert(0, os.path.join(RW, "tests"))
    sys.path.insert(0, "../2024-dispatch-log")
    import numpy as np
    import pandas as pd
    import xgboost as xgb
    import common as research
    from helpers import TempData, equality_case
    from roadwatch import detect
    from roadwatch.common import DAY, HIST, OBS_MIN
    good = pd.read_csv("../2026-crash-reports/work/stations.csv").good.values == 1
    with TempData() as tmp:
        det = detect.Detector(download=False)
        S = det.S
        day, usual, exp_default, r0, own = equality_case(tmp, S)
        for k, src in zip(("xt_speed", "xt_occ", "xt_flow"), ("speed", "occ", "flow")):
            usual[k] = usual[src]
        det._usual[day] = usual
        det.update()                                              # parses the live files into day arrays
        n = len(exp_default)
        raw = {k: det.day(k, day).copy() for k in ("speed", "occ", "flow", "obs")}
    nb = research.chain(S.fwy.values, S["dir"].values, S.abs_pm.values, good)
    pm = S.abs_pm.values
    du = np.where(nb["up1"] >= 0, np.abs(pm[np.maximum(nb["up1"], 0)] - pm), np.nan)
    dd = np.where(nb["dn1"] >= 0, np.abs(pm[np.maximum(nb["dn1"], 0)] - pm), np.nan)
    meas = (raw["obs"] >= OBS_MIN) & (raw["speed"] > 0)
    V, O, Q = (np.where(meas, raw[k], np.nan).astype(np.float32) for k in ("speed", "occ", "flow"))
    # scored: measuring (% observed >= 50) now and on at least 9 of the 12 steps before, written out plainly
    m50 = raw["obs"] >= OBS_MIN
    ok = np.zeros((DAY, len(S)), bool)
    for t in range(12, DAY):
        ok[t] = m50[t] & (m50[t - 12:t].sum(0) >= 9)
    a, b = r0, r0 + n
    lo = a - (research.HIST - 1)
    g = np.arange(day * DAY + a, day * DAY + b)
    sel = np.zeros((n, len(S)), bool)
    sel[:, own] = ok[a:b][:, own]
    tt, jj = np.nonzero(sel)
    X = research.features(V[lo:b], O[lo:b], Q[lo:b], tuple(usual[k][lo:b] for k in ("speed", "occ", "flow")), nb, du, dd,
                          g % DAY, ((g // DAY) + 6) % 7, (tt, jj))
    bst = xgb.Booster()
    bst.load_model(os.path.join(AR, "final_e51_days203_big_0.json"))
    z = np.full((n, len(S)), np.nan, np.float32)
    z[tt, jj] = bst.inplace_predict(X, predict_type="margin")
    out = os.path.join(RW, "tests", "fixtures", "xt", "live_expected.npz")
    np.savez_compressed(out, scores=z[:, own])
    print("fixture", out, "scores", int(np.isfinite(z).sum()), "rows from", r0, "to", r0 + n)


if __name__ == "__main__":
    {"manifest": manifest, "fixture": fixture}[sys.argv[1]]()
