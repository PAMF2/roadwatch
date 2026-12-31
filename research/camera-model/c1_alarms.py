"""Stage C (plan.md): does 'sensor alarm AND camera confirms' raise precision against the highway patrol log?

  python c1_alarms.py --dry   training-span events only (before 14:00 Pacific), descriptive -> results/dry_C.json
  python c1_alarms.py         training and test span; refuses before the freeze + 15 min and when frozen.json does
                              not match. Events younger than 60 minutes at the last read of the log are 'open'
                              (their truth is not complete) and left out of every table.

Events are built with the live product's rule (roadwatch/detect.py build_events, copied here)."""
import datetime as dt, hashlib, json, os, pickle, sys, time
import numpy as np, pandas as pd
from common import *
from lib import *
from stagea import *
from stageb import *

dry = "--dry" in sys.argv
TIERS = ["confirmed", "month", "week", "day"]
sha = {f: hashlib.sha256(open(HERE + "/model/" + f, "rb").read()).hexdigest() for f in ("stageA_B.pt", "stageB.pkl")}
if not dry:
    fz = json.load(open(HERE + "/frozen.json"))
    assert all(fz[f] == sha[f] for f in sha), "model files differ from frozen.json"
    assert time.time() >= T_FREEZE + 900, "wait 15 minutes after the freeze"


def unix(s): return pacific_unix(s)


def build_events(alarms):
    """roadwatch rule: an alarm joins an event of the same route and direction when it comes at most 15 minutes after
    the event's latest alarm, at most 60 after its first, within 2 miles (postmile) of one of its stations. Level =
    strictest; time and place = first alarm at that level."""
    rank = {n: i for i, n in enumerate(TIERS)}
    rows = sorted([a for a in alarms if a["level"] in rank], key=lambda a: (a["alarm_time"], rank[a["level"]], a["station"]))
    open_ev, out = {}, []
    for a in rows:
        t = unix(a["alarm_time"]); key = (a["route"], a["direction"]); ev = None
        for e in open_ev.get(key, []):
            if t - e["_last"] <= 900 and t - e["_first"] <= 3600 and min(abs(a["abs_pm"] - pm) for pm in e["_pm"]) <= 2.0: ev = e; break
        if ev is None:
            ev = {"_first": t, "_last": t, "_pm": [], "_lead": None, "route": a["route"], "direction": a["direction"], "district": a["district"]}
            open_ev.setdefault(key, []).append(ev); out.append(ev)
        ev["_last"] = t; ev["_pm"].append(a["abs_pm"])
        if ev["_lead"] is None or rank[a["level"]] < rank[ev["_lead"]["level"]]: ev["_lead"] = a
    ev = []
    for e in out:
        a = e["_lead"]
        ev.append({"id": "%s-%s" % (a["alarm_time"], a["station"]), "route": e["route"], "direction": e["direction"], "district": e["district"],
                   "t": unix(a["alarm_time"]), "level": a["level"], "lat": a["lat"], "lon": a["lon"], "speed": a["speed_mph"], "usual": a["usual_speed_mph"],
                   "n_alarms": len(e["_pm"])})
    return pd.DataFrame(ev)


def load_alarms(p):
    out = []
    for l in open(p, encoding="utf-8"):
        try: out.append(json.loads(l))
        except Exception: pass
    return out


_T = pd.read_csv(CACHE + "/todo.csv")                       # only monitor stills of the alarm hours (memory)
MA = ModelA("B"); FD = Feats("dino", keys=set(_T.key[_T.key.str.startswith("mon") & (_T.t >= DAY0 + 8 * 3600)])); F = FD
M = pickle.load(open(HERE + "/model/stageB.pkl", "rb")); Q = Seqs(F, FD, MA)
I = pd.read_parquet(CACHE + "/incidents.parquet"); t_log = float(I.seen.max())
cams = pd.read_csv(CACHE + "/cams.csv")
T = pd.read_csv(CACHE + "/todo.csv"); T = T[T.key.str.startswith("mon")]; T["k"] = T.key.str.split("/").str[1].astype(int)
by = {k: g.sort_values("t") for k, g in T.groupby("k")}
res = {"dry": dry, "sha256": sha, "sets": {}}
allev = []
for setname, path in (("product", RW + "/data/alarms.jsonl"), ("research", "../2026-crash-reports/alarms.jsonl")):
    A = load_alarms(path)
    if setname == "research":            # the research file mixes two models: keep the one that is not the product's
        A = [a for a in A if "040712" in a.get("model", "")]
    EV = build_events(A)
    EV = EV[(EV.t < (T_CUT_B if dry else T_FREEZE))].reset_index(drop=True)
    # truth, the product's rule: same route, within 3 km, logged 30 min before to 60 after
    col, anyi = [], []
    for e in EV.itertuples():
        d = metres(e.lat, e.lon, I.lat.values, I.lon.values)
        m = (d <= 3000) & (I.route.values == e.route) & (I.t.values >= e.t - 1800) & (I.t.values <= e.t + 3600)
        col.append(bool((m & I.collision.values).any())); anyi.append(bool(m.any()))
    EV["collision"], EV["incident"] = col, anyi
    EV["open"] = EV.t > t_log - 3600
    # cameras: monitored, same route, within 2 km; sequence like B2 around the alarm time
    seqs = []
    for j, e in enumerate(EV.itertuples()):
        c = cams[(cams.route == e.route)]
        d = metres(e.lat, e.lon, c.lat.values, c.lon.values)
        for k, dist, cdir in zip(c.k.values[d <= 2000], d[d <= 2000], c.dir.values[d <= 2000]):
            g = by.get(int(k))
            if g is None: continue
            t = g.t.values
            a = g.key[(t >= e.t - 300) & (t <= e.t + 900)].tolist(); b = g.key[(t >= e.t - 3600) & (t <= e.t - 900)].tolist()
            seqs.append({"ev": j, "k": int(k), "dist": float(dist), "same_dir": cdir == e.direction, "t0": e.t, "after": a, "before": b, "cons": "B2",
                         "sun": float(sun_elevation(e.t, e.lat, e.lon))})
    SQ = pd.DataFrame(seqs)
    EV["n_cams"] = SQ.groupby("ev").size().reindex(EV.index).fillna(0).astype(int).values if len(SQ) else 0
    EV["score"] = np.nan; EV["cong"] = np.nan; EV["cam"] = -1; EV["heldout_cam"] = -1
    if len(SQ):
        keep, X, E, H = Q.build(SQ, crossfit_before=T_CUT_B)
        if M.get("rep") == "hid": E = H
        SQ = SQ.iloc[keep].reset_index(drop=True); SQ["score"] = apply_B(M["model"], X, E); SQ["cong"] = X[:, 1]
        best = SQ.sort_values("score", ascending=False).drop_duplicates("ev").set_index("ev")
        EV["score"] = best.score.reindex(EV.index).values; EV["cam"] = best.k.reindex(EV.index).fillna(-1).astype(int).values
        EV["cong"] = SQ.groupby("ev").cong.max().reindex(EV.index).values
        EV["heldout_cam"] = [int(is_test_cam(k)) if k >= 0 else -1 for k in EV.cam]
        SQ.drop(columns=["after", "before"]).assign(set=setname).to_parquet(HERE + "/results/%s_C_%s_cams.parquet" % ("dry" if dry else "test", setname), index=False)
    EV["span"] = np.where(EV.t < T_CUT_B, "train", "test"); EV["set"] = setname; allev.append(EV)

    def table(m, score, thr):
        rows = []
        for name, th in thr:
            kk = m & ((score >= th) if th is not None else True)
            n = int(kk.sum()); c = int(EV.collision[kk].sum()); a = int(EV.incident[kk].sum())
            rows.append({"camera_rule": name, "kept": n, "collision": c, "precision_collision": c / n if n else np.nan, "ci_collision": wilson(c, n),
                         "any_incident": a, "precision_incident": a / n if n else np.nan, "ci_incident": wilson(a, n)})
        return rows

    closed = ~EV.open.values; hasc = np.isfinite(EV.score.values)
    thr_b = [("alarm alone (camera in reach, scored)", None)] + [("confirmer score in the top %s%% of calm twins" % n[3:], v) for n, v in M["thr"].items()]
    cq = EV.cong.values[hasc & (EV.span.values == "train")]
    thr_a = [("stage A congested, highest still above %s" % n, float(v)) for n, v in MA.B["thr"].items()]
    out = {"events": int(len(EV)), "closed": int(closed.sum()), "with_monitored_camera_within_2km": int((EV.n_cams > 0).sum()), "with_camera_score": int(hasc.sum()),
           "all_events_no_camera_needed": {sp: table(closed & (EV.span.values == sp), EV.score.values, [("every alarm event", None)]) for sp in ("train", "test")}}
    for sp in ("train", "test"):
        for cname, cm in (("all cameras", hasc), ("held-out cameras", hasc & (EV.heldout_cam.values == 1)), ("seen cameras", hasc & (EV.heldout_cam.values == 0))):
            m = closed & cm & (EV.span.values == sp)
            out["%s | %s" % (sp, cname)] = {"confirmer": table(m, EV.score.values, thr_b), "stage_A_congested": table(m, EV.cong.values, thr_a)}
            for lvl in ("month", "week", "day"):
                ml = m & (EV.level.values == lvl)
                if cname == "all cameras" and ml.sum() >= 5: out["%s | %s | tier %s" % (sp, cname, lvl)] = {"confirmer": table(ml, EV.score.values, thr_b)}
    # AUC of the camera score for 'this alarm has a logged collision / incident'
    for sp in ("train", "test"):
        m = closed & hasc & (EV.span.values == sp)
        if m.sum() >= 10:
            out["auc | " + sp] = {"n": int(m.sum()), "collision": boot_auc(EV.collision.values[m], EV.score.values[m], EV.cam.values[m], 500),
                                  "incident": boot_auc(EV.incident.values[m], EV.score.values[m], EV.cam.values[m], 500),
                                  "collision_by_stage_A_congested": auc(EV.collision.values[m], EV.cong.values[m]),
                                  "incident_by_stage_A_congested": auc(EV.incident.values[m], EV.cong.values[m])}
    res["sets"][setname] = out
    print("\n==", setname, "events", len(EV), "| closed", int(closed.sum()), "| camera within 2 km", int((EV.n_cams > 0).sum()), "| scored", int(hasc.sum()))
    for key in out:
        if isinstance(out[key], dict) and "confirmer" in out[key]:
            print(key); print(pd.DataFrame(out[key]["confirmer"])[["camera_rule", "kept", "collision", "precision_collision", "any_incident", "precision_incident"]].round(3).to_string(index=False))
    for sp in ("train", "test"):
        if "auc | " + sp in out: print("auc", sp, json.dumps(out["auc | " + sp], default=float))
pd.concat(allev).to_parquet(HERE + "/results/%s_C_events.parquet" % ("dry" if dry else "test"), index=False)
json.dump(res, open(HERE + "/results/%s_C.json" % ("dry" if dry else "test"), "w", newline="\n"), indent=1, default=float)
