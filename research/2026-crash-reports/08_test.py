"""Stage 4b. The sealed test (1-14 Dec 2026). Opens it ONCE: needs frozen.json, writes test_opened.json, scores every
detector with its frozen threshold, saves results.json. A second run does not score anything: it only rebuilds
results.md and figure.png from results.json (09_report.py).

  python 08_test.py"""
import hashlib
import os
import pickle
import sys
import time

import numpy as np

from c26 import (ROOT, WORK, DISTRICTS, DAY, LEAD, TARGETS, SPANS, read_json, write_json, stations, span_idx, rd)
from ev26 import Ev, op_summary
from f26 import load_block, ext_of, build, add_G, HIST
from m17 import score_days, load_scores, score_store, put_day

R2 = "--r2" in sys.argv                     # round two: frozen2.json, six unseen districts
sys.argv = [a for a in sys.argv if a != "--r2"]
SUF = "2" if R2 else ""
RJ = os.path.join(ROOT, f"results{SUF}.json")
OPENED = os.path.join(ROOT, f"test_opened{SUF}.json")
FROZEN = os.path.join(ROOT, f"frozen{SUF}.json")
S_NEW, S_LIVE = ("NEW2", "REF2") if R2 else ("NEW", "NEWLIVE")


def transform(frozen, key, Sc):
    """Score transform frozen with the model (round two may freeze the 'rise' score)."""
    beta = frozen.get(key, {}).get("rise_beta")
    if beta:
        import importlib
        return importlib.import_module("05_fit").rise(Sc, float(beta))
    return Sc


def score_new(frozen, day0, day1, dists, key="new", store="NEW"):
    """Scores of a frozen new model for days [day0, day1) into work/sc_<store>.dat."""
    S = stations()
    M = pickle.load(open(os.path.join(WORK, frozen[key]["model_file"]), "rb"))
    from fastpred import Fast
    gb, used, names = Fast(M["model"]), set(M["inputs"]), M["all_inputs"]
    keep_c = np.array([n in used for n in names])
    _, done, dp = score_store(store)
    for dist in dists:
        di = DISTRICTS.index(dist)
        own = np.nonzero(S.district.values == dist)[0]
        ext = ext_of(own, S)
        for d in range(day0, day1):
            if done[di, d]:
                continue
            B, loc = load_block(d * DAY - HIST, (d + 1) * DAY, ext, S)
            tt, jj = np.nonzero(B.scorable[HIST:][:, loc[own]])
            z = np.full((DAY, len(own)), np.nan, np.float32)
            if len(tt):
                X, nm = build(B, tt + HIST, loc[own][jj])
                if any(x.startswith("G_") for x in names):
                    X, nm = add_G(X, nm, own[jj])
                assert nm == names
                z[tt, jj] = gb.decision_function(X[:, keep_c])
            put_day(store, d, own, z)
            done[di, d] = True
            np.save(dp, done)
        print(store, "scored, district", dist, flush=True)


def open_test():
    frozen = read_json(FROZEN)
    if os.path.exists(OPENED):
        raise SystemExit("the test was opened before")
    dists = frozen["districts"]
    have = np.load(os.path.join(WORK, "have.npy"))
    prof = np.load(os.path.join(WORK, "profile_done.npy"))
    a, b = SPANS["test"]
    for d in dists:
        di = DISTRICTS.index(d)
        assert have[di, a:b].all() and prof[di, a:b].all(), f"district {d}: 1-14 Dec not complete"
    for key in ("new", "live"):
        if frozen.get(key):
            assert hashlib.sha256(open(os.path.join(WORK, frozen[key]["model_file"]), "rb").read()).hexdigest() == \
                frozen[key]["model_sha256"]
    write_json(OPENED, {"opened_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "districts": dists,
                        "frozen_sha256": hashlib.sha256(open(FROZEN, "rb").read()).hexdigest()})


def main(parts):
    """parts: open (mark the test as opened), new / base (scoring; may run in two processes), eval (measures)."""
    frozen = read_json(FROZEN)
    dists = frozen["districts"]
    a, b = SPANS["test"]
    if "open" in parts:
        open_test()
    assert os.path.exists(OPENED)
    orig = os.path.join(ROOT, "frozen_round1_original.json")       # round one: frozen.json later got one more key
    ref = orig if (not R2 and os.path.exists(orig)) else FROZEN
    assert read_json(OPENED)["frozen_sha256"] == hashlib.sha256(open(ref, "rb").read()).hexdigest()
    if os.path.exists(RJ):
        print("results.json exists: the sealed numbers were computed before; only the report is rebuilt")
        return
    t0 = time.time()
    if "new" in parts:
        score_new(frozen, a, b, dists, "new", S_NEW)
        if frozen.get("live"):
            score_new(frozen, a, b, dists, "live", S_LIVE)
    if "base" in parts:
        score_days(["R1", "R2", "CA", "GB17", "PF17"], a, b, dists)
    print("scoring done", round(time.time() - t0), "s", flush=True)
    if "eval" not in parts:
        return
    di = [DISTRICTS.index(d) for d in dists]
    for n in [S_NEW, "R1", "R2", "CA", "GB17", "PF17"] + ([S_LIVE] if frozen.get("live") else []):
        assert np.load(os.path.join(WORK, f"sc_{n}_done.npy"))[di, a:b].all(), f"{n}: test days not all scored"

    all_dists = dists
    dists = frozen.get("test_districts", dists)             # round two: the six districts never scored before
    ev = Ev("test", dists)
    R = {"districts": dists, "collisions_near": ev.n_near, "collisions_in_range": ev.nC,
         "stations": int(ev.cols.sum()), "measuring_station_days_per_day": float(ev.meas.sum() / DAY / ev.days),
         "clear_share": float(ev.clear.sum() / max(ev.meas.sum(), 1)),
         "groups": {"rush": int(ev.rush.sum()), "other": int((~ev.rush).sum()), "day": int(ev.daylight.sum()),
                    "night": int((~ev.daylight).sum())},
         "by_district_n": {int(d): int((ev.district == d).sum()) for d in dists}, "det": {}, "curves": {}}
    # ceiling
    ce = ev.ceiling()
    R["ceiling"] = {}
    vis_any = ce["nearest", "any"][0]
    for (sname, k), (now, ow, new, ow_new) in ce.items():
        m, _, _, w = ev.boot(now.astype(float))
        m2, _, _, w2 = ev.boot(new.astype(float))
        R["ceiling"][f"{sname}|{k}"] = {"now": m, "ci": w, "other_weeks": float(np.nanmean(ow)), "started": m2,
                                       "started_ci": w2, "started_other_weeks": float(np.nanmean(ow_new))}
        for g, sel in (("rush", ev.rush), ("other", ~ev.rush), ("day", ev.daylight), ("night", ~ev.daylight)):
            R["ceiling"][f"{sname}|{k}"][g] = [float(now[sel].mean()), float(np.nanmean(ow[sel]))]
    # detectors
    dets = [("NEW", frozen["new"]["levels"], "new model, validation thresholds"),
            *([("NEWLIVE", frozen["live"]["levels"], "new model without lane inputs (runs live)")] if frozen.get("live") else []),
            ("R1", frozen["comparators"]["R1"]["levels"], "classic rule R1"),
            ("R2", frozen["comparators"]["R2"]["levels"], "classic rule R2"),
            ("CA", frozen["comparators"]["CA"]["levels"], "California algorithm"),
            ("GB17", frozen["comparators"]["GB17"]["levels"], "2017 profile model, thresholds set again on validation 2026"),
            ("PF17", frozen["comparators"]["PF17"]["levels"], "2017 profile-free model, thresholds set again on validation 2026"),
            ("GB17@2017", frozen["thresholds_2017"]["GB17"], "2017 profile model, 2017 thresholds"),
            ("PF17@2017", frozen["thresholds_2017"]["PF17"], "2017 profile-free model, 2017 thresholds")]
    keep = {}
    for name, lv, label in dets:
        store = {"NEW": S_NEW, "NEWLIVE": S_LIVE}.get(name, name.split("@")[0])
        Sc = load_scores(store, ev.i0, ev.i1, LEAD, ev.cidx)
        if name in ("NEW", "NEWLIVE"):
            Sc = transform(frozen, "new" if name == "NEW" else "live", Sc)
        R["det"][name] = {"label": label, "levels": {}}
        for t in TARGETS:
            if not lv.get(t):
                continue
            k = lv[t]["k"]
            if isinstance(k, str):
                k = tuple(int(x) for x in k.split(" of "))
            r = ev.evaluate(Sc, lv[t]["th"], k, detail=True)
            o = op_summary(ev, r)
            o["val_share"], o["val_fa_rate"] = lv[t].get("val_share"), lv[t].get("val_fa_rate")
            o["visible_detected"] = ev.boot(r["det"].astype(float), vis_any)[::3]
            o["groups"] = {g: op_summary(ev, r, sel) for g, sel in (("rush", ev.rush), ("other", ~ev.rush),
                                                                    ("day", ev.daylight), ("night", ~ev.daylight))}
            sd = ev.sdist
            o["districts"] = {}
            for d in dists:
                sel = ev.district == d
                cs = sd == d
                o["districts"][int(d)] = {
                    "n": int(sel.sum()), "share": float(r["det"][sel].mean()) if sel.any() else np.nan,
                    "base_weeks": float(np.nanmean(r["base_weeks"][sel])) if sel.any() else np.nan,
                    "fa_rate": float(r["false_by_station"][cs].sum() / max(ev.clear[:, cs].sum() / DAY, 1e-9))}
            R["det"][name]["levels"][t] = o
            keep[name, t] = r["det"]
        if "@" not in name:
            from c26 import threshold_grid
            cv = ev.curve(Sc, grid=threshold_grid(Sc[LEAD:][ev.meas], n=60), ks=(1,))
            R["curves"][name] = {"fa_rate": cv.fa_rate.tolist(), "share": cv.share.tolist()}
        del Sc
        print("evaluated", name, flush=True)
    # paired differences
    R["paired"] = {}
    for t in TARGETS:
        R["paired"][t] = {}
        for other in ("R1", "R2", "CA", "GB17", "PF17", "GB17@2017", "PF17@2017", "NEWLIVE"):
            if ("NEW", t) in keep and (other, t) in keep:
                m, cd, cs, w = ev.boot(keep["NEW", t].astype(float) - keep[other, t])
                R["paired"][t][other] = {"diff": m, "ci_day": cd, "ci_station": cs, "ci": w}
    if frozen.get("high_precision"):                        # the "confirmed" tier, on the unseen districts
        import hp26
        hp = hp26.HP("test", dists)
        Sc = transform(frozen, "new", load_scores(S_NEW, hp.ev.i0, hp.ev.i1, LEAD, hp.ev.cidx))
        thl = {t: frozen["new"]["levels"][t]["th"] for t in TARGETS}
        R["hp"] = {"levels": {}, "curve": hp.pr_curve(Sc, thl)}
        for key, sets in frozen["high_precision"]["levels"].items():
            R["hp"]["levels"][key] = {tag: (dict(hp.apply(Sc, sets[tag], thl), setting=sets[tag]) if sets.get(tag) else None)
                                      for tag in ("with_rules", "score_only")}
        del Sc, hp
        print("evaluated high-precision level", flush=True)
    if R2:                                                  # all nine districts together (4, 7, 12 seen in round one)
        ev9 = Ev("test", all_dists)
        R["all_nine"] = {"collisions_in_range": ev9.nC, "det": {}}
        for name, lv, label in dets:
            if "@" in name:
                continue
            store = {"NEW": S_NEW, "NEWLIVE": S_LIVE}.get(name, name)
            Sc = load_scores(store, ev9.i0, ev9.i1, LEAD, ev9.cidx)
            if name in ("NEW", "NEWLIVE"):
                Sc = transform(frozen, "new" if name == "NEW" else "live", Sc)
            R["all_nine"]["det"][name] = {}
            for t in TARGETS:
                k = lv[t]["k"]
                if isinstance(k, str):
                    k = tuple(int(x) for x in k.split(" of "))
                r = ev9.evaluate(Sc, lv[t]["th"], k, detail=True)
                o = op_summary(ev9, r)
                R["all_nine"]["det"][name][t] = {x: o[x] for x in ("share", "ci", "fa_rate", "base_weeks", "detected", "n")}
            del Sc
    np.savez(os.path.join(WORK, f"test{SUF}_det.npz"), **{f"{n}|{t}": v for (n, t), v in keep.items()},
             tc=ev.tc, nearest=ev.nearest, visible_any=vis_any)
    R["built_utc"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    write_json(RJ, R)


if __name__ == "__main__":
    main([x for x in sys.argv[1:]] or ["open", "new", "base", "eval"])
    import importlib
    importlib.import_module("09_report").main(SUF)
