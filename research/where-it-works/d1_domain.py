"""Strong / do-not-trust domains and the practical fixes. Usage: python d1_domain.py A|B disc|conf
disc: searches and freezes domain_<base>.json (definitions, thresholds, station lists). conf: reads them once."""
import itertools
import json
import os
import sys

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ[_k] = "2"
sys.dont_write_bytecode = True
import numpy as np
import pandas as pd

import hl
from hl import W, ROOT, daily, boot

base, per = sys.argv[1], sys.argv[2]
span = hl.SPAN[per]
P = lambda n_: os.path.join(W, f"{base}_{span}_{n_}")
FZD = json.load(open(os.path.join(ROOT, "frozen_disc.json")))
DOM_PATH = os.path.join(ROOT, f"domain_{base}.json")
TARGETS = {"day": 1.0, "week": 1 / 7.0, "month": 1 / 30.4}


def merge(g_step, fwy, dirc, pm, link_mi=2.0, link_steps=3):
    """Event id of each alarm: same route and direction, <= 2 miles and <= 15 min apart, chained (as hp26.merge)."""
    n_ = len(g_step)
    parent = np.arange(n_)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    key = fwy.astype(np.int64) * 8 + dirc
    order = np.lexsort((g_step, key))
    ks, ts, ps = key[order], g_step[order], pm[order]
    a = 0
    for b in range(1, n_ + 1):
        if b == n_ or ks[b] != ks[a]:
            for i in range(a, b):
                for j in range(i + 1, b):
                    if ts[j] - ts[i] > link_steps:
                        break
                    if abs(ps[j] - ps[i]) <= link_mi:
                        ri, rj = find(order[i]), find(order[j])
                        if ri != rj:
                            parent[rj] = ri
            a = b
    return np.array([find(i) for i in range(n_)])


# ------------------------------------------------------------------ engines
if base == "A":
    sys.path.insert(0, "../2026-crash-reports")
    import c26
    from c26 import LEAD
    from ev26 import Ev

    ev = Ev(span, list(c26.DISTRICTS))
    nT, n, D = ev.nT, len(ev.cidx), ev.days
    Sc = np.load(P("sc.npy"))
    clear = ev.clear
    S = ev.S
    cx = ev.cidx
    gid = cx
    loc = np.full(ev.N, -1, np.int64)
    loc[cx] = np.arange(n)
    lanes, fwy, pm, district = S.lanes.values[cx], S.fwy.values[cx], S.abs_pm.values[cx], S.district.values[cx]
    dirc = pd.Categorical(S["dir"].values[cx], categories=["N", "S", "E", "W"]).codes
    up1 = np.where(S.up1.values[cx] >= 0, loc[np.maximum(S.up1.values[cx], 0)], -1)
    dn1 = np.where(S.dn1.values[cx] >= 0, loc[np.maximum(S.dn1.values[cx], 0)], -1)
    obs = np.load(P("obs.npy"))
    C = hl.coll("A", per)
    assert (C.ci.values == ev.cids).all()
    ic = np.floor(ev.tc / 5.0).astype(np.int64)
    c_rs, c_rn, c_s = np.clip(ic + 1 - ev.i0, 0, nT), np.clip(ic - ev.i0, 0, nT - 1), loc[ev.nearest]
    severe = ((C.inj.fillna(0) + C.killed.fillna(0)) > 0).values
    Wp, okp = ev._win(ev.tc[ev.pc])
    POS = np.zeros((nT, n), bool)
    rr, cc = np.nonzero(okp)
    POS[Wp[rr, cc], ev.ps[rr]] = True
    fz = c26.read_json("../2026-crash-reports/frozen2.json")["new"]["levels"]
    LEVELS = {k: (v["th"], 1) for k, v in fz.items()}
    GRID = np.r_[np.linspace(LEVELS["day"][0] - 0.6, 3.0, 37), np.linspace(3.15, 4.8, 12)]

    def alarm_list(th, k=1):
        on, _ = ev.onsets(Sc, th, k)
        return np.nonzero(on)

    def detect(t, s):
        M = np.zeros((nT, n), bool)
        M[t, s] = True
        return ev._per_collision(ev._hit(M)[0])

    def strict_of(t, s):
        return POS[t, s]

    def nbflag(t, s, th):
        F = Sc[LEAD:] >= th
        out = np.zeros(len(t), bool)
        for idx in (up1, dn1):
            have = idx[s] >= 0
            for l in range(-3, 4):
                out |= F[np.clip(t + l, 0, nT - 1), np.maximum(idx[s], 0)] & have
        return out, (up1[s] >= 0) | (dn1[s] >= 0)
else:
    sys.path.insert(0, "../2024-dispatch-log")
    import common as cm
    import evalx

    ctx = evalx.context(span)
    nT, n, D = ctx.T, ctx.N, ctx.T // 288
    fzj = json.load(open("../2024-dispatch-log/frozen.json"))["detectors"]["GB"]
    LEVELS = {k: (v["th"], int(v["k"])) for k, v in fzj.items()}
    Sd = np.fromfile(os.path.join(cm.WORK, f"score_GB_{span}.f16"), np.float16).reshape(nT, n)
    CUT = 0.0
    ks_, zs_ = [], []
    with np.errstate(invalid="ignore"):
        for a in range(0, nT, 720):
            x = Sd[a:a + 720].astype(np.float32)
            t_, s_ = np.nonzero(x >= CUT)
            ks_.append(s_.astype(np.int64) * nT + t_ + a)
            zs_.append(x[t_, s_])
    del Sd
    KEY, Z = np.concatenate(ks_), np.concatenate(zs_)
    o_ = np.argsort(KEY, kind="stable")
    KEY, Z = KEY[o_], Z[o_]
    del ks_, zs_, o_
    print("candidate steps", len(KEY), flush=True)
    clear = np.load(P("clear.npy"))
    nearcol = ctx.nearcol
    del ctx.busy
    sen = cm.sensors()
    gid = np.arange(n)
    fwy, pm, district = sen.fwy.values, sen.abs_pm.values, sen.district.values
    dirc = pd.Categorical(sen["dir"].values, categories=["N", "S", "E", "W"]).codes
    up1, dn1 = sen.up1.values, sen.dn1.values
    lanes = np.full(n, 4)
    obs = None
    sel = ctx.inr & ctx.col
    C = hl.coll("B", per)
    assert len(C) == sel.sum()
    ic = np.floor(C.trel.values / 5.0).astype(np.int64)
    c_rs, c_rn, c_s = np.clip(ic + 1, 0, nT), np.clip(ic, 0, nT - 1), C.nearest.values
    severe = C.desc.fillna("").str.startswith("1179").values
    GRID = np.r_[np.linspace(0.05, 2.6, 35), np.linspace(2.7, 4.0, 14)]

    def alarm_list(th, k=1):
        keys = evalx.sparse_onsets(KEY[Z >= th], nT, k)
        return keys % nT, keys // nT

    def detect(t, s):
        keys = np.sort(s.astype(np.int64) * nT + t)
        b_ = ctx.ps * nT
        okk = (ctx.hi >= 0) & (ctx.lo < nT) & (ctx.hi >= ctx.lo)
        i0 = np.searchsorted(keys, b_ + np.clip(ctx.lo, 0, nT - 1), "left")
        i1 = np.searchsorted(keys, b_ + np.clip(ctx.hi, 0, nT - 1), "right")
        return (np.bincount(ctx.pe, (i1 > i0) & okk, minlength=len(ctx.ev)) > 0)[sel]

    def strict_of(t, s):
        return nearcol[t, s]

    def nbflag(t, s, th):
        K = KEY[Z >= th]
        out = np.zeros(len(t), bool)
        for idx in (up1, dn1):
            have = idx[s] >= 0
            for l in range(-3, 4):
                tt = t + l
                q = np.maximum(idx[s], 0).astype(np.int64) * nT + np.clip(tt, 0, nT - 1)
                out |= evalx.member(K, q) & have & (tt >= 0) & (tt < nT)
        return out, (up1[s] >= 0) | (dn1[s] >= 0)

state = np.load(P("state.npy"))
bott = np.load(P("bott.npy"))
hour_t = (np.arange(nT) % 288) // 12
c_hour = (C.trel.values % 1440) // 60
dy = C.dayi.values
worst = np.isin(gid, FZD[f"{base}_worst5"])
clear_day = clear.reshape(D, -1).sum(1) / 288.0
nC = len(C)
print(base, per, "collisions", nC, "stations", n, flush=True)

# ------------------------------------------------------------------ atoms
ST = {"dense": [2], "flowing": [1, 2], "dense_or_congested": [2, 3], "not_sparse": [1, 2, 3], "sparse": [0], "sparse_or_free": [0, 1],
      "congested": [3], "not_congested": [0, 1, 2]}
TXT = {"dense": "dense flowing traffic before (speed >= 50 mph, occupancy >= 7%)", "flowing": "flowing traffic with vehicles (speed >= 50 mph, occupancy >= 3%)",
       "dense_or_congested": "dense or congested traffic before (occupancy >= 7% or speed < 50 mph)", "not_sparse": "not sparse (occupancy >= 3% or speed < 50 mph)",
       "sparse": "sparse traffic before (speed >= 50 mph, occupancy < 3%)", "sparse_or_free": "light traffic before (speed >= 50 mph, occupancy < 7%)",
       "congested": "already congested before (speed < 50 mph)", "not_congested": "not congested before (speed >= 50 mph)",
       "nobott": "not a recurring bottleneck hour of the station", "bott": "recurring bottleneck hour", "notworst": "station not among the worst 5% for false alarms",
       "lanes4": "4 or more lanes", "lanes3": "3 lanes or fewer", "daytime": "05:00-19:00", "nighttime": "19:00-05:00", "full": "all lanes observed (100%)",
       "d400": "collision within 400 m of a measuring station", "far": "collision 400-800 m from the nearest measuring station",
       "two": "2 or more measuring stations within 800 m", "one": "only 1 measuring station within 800 m"}
FAMILY = {**{k: "state" for k in ST}, "nobott": "bott", "bott": "bott", "notworst": "worst", "lanes4": "lanes", "lanes3": "lanes", "daytime": "time",
          "nighttime": "time", "full": "obs", "d400": "geo1", "far": "geo1", "two": "geo2", "one": "geo2"}


def atom(name):
    """(matrix mask [nT, n] or None if it does not restrict alarms, collision mask [nC])."""
    if name in ST:
        return np.isin(state[:nT], ST[name]), np.isin(state[c_rs, c_s], ST[name])
    if name in ("nobott", "bott"):
        m = bott if name == "bott" else ~bott
        return m, m[c_rn, c_s]
    if name == "notworst":
        return np.broadcast_to(~worst[None], (nT, n)), ~worst[c_s]
    if name in ("lanes4", "lanes3"):
        v = lanes >= 4 if name == "lanes4" else lanes <= 3
        return np.broadcast_to(v[None], (nT, n)), v[c_s]
    if name in ("daytime", "nighttime"):
        v = (hour_t >= 5) & (hour_t < 19)
        cv = (c_hour >= 5) & (c_hour < 19)
        if name == "nighttime":
            v, cv = ~v, ~cv
        return np.broadcast_to(v[:, None], (nT, n)), cv
    if name == "full":
        return obs == 100, (obs == 100)[c_rn, c_s]
    if name in ("d400", "far"):
        v = C.dist.values <= 400
        return None, v if name == "d400" else ~v
    if name in ("two", "one"):
        v = C.n_sta.values >= 2
        return None, v if name == "two" else ~v
    if name == "severe":
        return None, severe
    if name == "tow":
        return None, C.tow.values == 1
    if name == "rear_end":
        return None, (C.ctype.fillna("") == "REAR END").values
    if name == "rush":
        return None, C.rush.values == 1
    raise KeyError(name)


def build(names):
    Dm, cm_ = np.ones((nT, n), bool), np.ones(nC, bool)
    for nm in names:
        m, c_ = atom(nm)
        if m is not None:
            Dm = Dm & m
        cm_ &= c_
    return Dm, cm_


def ci_share(yv, m):
    if m.sum() == 0:
        return [np.nan] * 3
    e, lo, hi, _ = boot(daily(dy[m], D, yv[m].astype(float), np.ones(m.sum())), lambda s: s[:, 0] / s[:, 1])
    return [e, lo, hi]


def events(t, s, strict):
    if len(t) == 0:
        return {"events": 0, "true": 0, "precision": np.nan, "lo": np.nan, "hi": np.nan, "per_day": 0.0}
    e = merge(t, fwy[s], dirc[s], pm[s])
    u, inv = np.unique(e, return_inverse=True)
    tr = np.zeros(len(u), bool)
    np.logical_or.at(tr, inv, strict)
    first = np.full(len(u), 10 ** 9)
    np.minimum.at(first, inv, t)
    dl = daily(first // 288, D, tr.astype(float), np.ones(len(u)))
    est, lo, hi, _ = boot(dl, lambda x: x[:, 0] / x[:, 1])
    return {"events": int(len(u)), "true": int(tr.sum()), "precision": est, "lo": lo, "hi": hi, "per_day": len(u) / D}


def measure(t, s, Dm, cm_, with_events=True, all_alarm_det=None):
    """Numbers of one alarm set restricted to a domain (Dm may be None = everywhere)."""
    a_in = np.ones(len(t), bool) if Dm is None else Dm[t, s]
    ti, si = t[a_in], s[a_in]
    det = detect(ti, si)
    cl = clear[ti, si]
    cd = clear_day if Dm is None else (clear & Dm).reshape(D, -1).sum(1) / 288.0
    fa_d = np.bincount(ti[cl] // 288, minlength=D)[:D].astype(float)
    e, lo, hi, _ = boot(np.stack([fa_d, cd], 1), lambda x: x[:, 0] / x[:, 1])
    out = {"collisions": int(cm_.sum()), "found": ci_share(det, cm_), "found_severe": ci_share(det, cm_ & severe),
           "n_severe": int((cm_ & severe).sum()), "alarms": int(a_in.sum()), "false": int(cl.sum()), "fa_rate": [e, lo, hi],
           "station_days": float(cd.sum()), "share_of_station_time": float(cd.sum() / clear_day.sum()),
           "share_of_collisions": float(cm_.mean()), "share_of_severe": float((cm_ & severe).sum() / max(severe.sum(), 1)),
           "alarm_match": float(strict_of(ti, si).mean()) if len(ti) else np.nan}
    if all_alarm_det is not None:
        out["found_any_alarm"] = ci_share(all_alarm_det, cm_)
    if with_events:
        out["events"] = events(ti, si, strict_of(ti, si))
    return out, det


_ALG = {}


def alarm_grid(th):
    th = float(th)
    if th not in _ALG:
        _ALG[th] = alarm_list(th, 1)
    return _ALG[th]


def sweep(Dm, cm_, grid=GRID):
    rows = []
    cd = clear_day.sum() if Dm is None else (clear & Dm).sum() / 288.0
    for th in grid:
        t, s = alarm_grid(th)
        a_in = np.ones(len(t), bool) if Dm is None else Dm[t, s]
        ti, si = t[a_in], s[a_in]
        det = detect(ti, si)
        rows.append((float(th), float(clear[ti, si].sum() / cd), float(det[cm_].mean()) if cm_.any() else np.nan))
    return np.array(rows)


def choose(cv):
    out = {}
    for k, tg in TARGETS.items():
        okk = cv[cv[:, 1] <= tg]
        out[k] = None if len(okk) == 0 else float(okk[np.lexsort((okk[:, 1], -okk[:, 2]))[0], 0])
    return out


def at_rate(cv, r):
    """Found share of a curve at false-alarm rate r (log-linear interpolation)."""
    o = np.argsort(cv[:, 1])
    x, y_ = np.log(np.maximum(cv[o, 1], 1e-9)), cv[o, 2]
    return float(np.interp(np.log(max(r, 1e-9)), x, y_))


R = {"base": base, "period": per, "collisions": nC, "severe": int(severe.sum())}
AL = {lev: alarm_list(*LEVELS[lev]) for lev in LEVELS}
tw, sw = AL["week"]
det_all = {lev: detect(*AL[lev]) for lev in LEVELS}
ALL_ATOMS_X = ["dense", "flowing", "dense_or_congested", "not_sparse", "not_congested", "nobott", "notworst", "daytime", "d400", "two"] + (["lanes4", "full"] if base == "A" else [])
ALL_ATOMS_Z = ["sparse", "sparse_or_free", "nighttime", "far", "one"] + (["lanes3"] if base == "A" else [])
ATOMS_X3 = ["severe", "dense", "dense_or_congested", "not_sparse", "two", "d400", "daytime", "rush"] + (["tow", "rear_end", "lanes4"] if base == "A" else [])
TXT.update({"severe": "injured or killed" if base == "A" else "ambulance en route (1179)", "tow": "tow away", "rear_end": "rear end", "rush": "rush hour (Mon-Fri 6-10, 15-19)"})
FAMILY.update({"severe": "sev", "tow": "tow", "rear_end": "type", "rush": "time"})

if per == "disc":
    overall = clear[tw, sw].sum() / clear_day.sum()
    cand = []
    cache = {}
    for r_ in (1, 2, 3):
        for combo in itertools.combinations(ALL_ATOMS_X, r_):
            if len({FAMILY[a] for a in combo}) < r_:
                continue
            Dm, cm_ = build(combo)
            if cm_.mean() < 0.20:
                continue
            akey = tuple(a for a in combo if FAMILY[a] not in ("geo1", "geo2"))
            if akey not in cache:
                a_in = Dm[tw, sw]
                cache[akey] = (detect(tw[a_in], sw[a_in]), clear[tw[a_in], sw[a_in]].sum() / max((clear & Dm).sum() / 288.0, 1e-9))
            det, rate = cache[akey]
            cand.append({"atoms": list(combo), "share_coll": float(cm_.mean()), "n": int(cm_.sum()), "found": float(det[cm_].mean()),
                         "fa_rate": float(rate), "ok": bool(rate <= overall)})
    cand.sort(key=lambda x: -x["found"])
    okc = [x for x in cand if x["ok"]]
    X = okc[0]["atoms"]
    zc = []
    for r_ in (1, 2):
        for combo in itertools.combinations(ALL_ATOMS_Z, r_):
            if len({FAMILY[a] for a in combo}) < r_:
                continue
            Dm, cm_ = build(combo)
            if cm_.mean() < 0.15:
                continue
            zc.append({"atoms": list(combo), "share_coll": float(cm_.mean()), "n": int(cm_.sum()), "found": float(det_all["week"][cm_].mean())})
    zc.sort(key=lambda x: x["found"])
    Zd = zc[0]["atoms"]
    print("overall weekly false-alarm rate", overall)
    print("top candidates (any rate):")
    for x in cand[:12]:
        print("  ", x)
    print("top candidates with false-alarm rate inside <= overall:")
    for x in okc[:12]:
        print("  ", x)
    print("do-not-trust candidates:")
    for x in zc[:8]:
        print("  ", x)
    # amended rule (plan.md, amendment): among conjunctions that restrict alarms, the largest found share at a threshold
    # re-set to give at most 1 false alarm per station-week inside the domain
    SG = GRID[(GRID >= LEVELS["week"][0] - 0.9) & (GRID <= LEVELS["month"][0] + 0.6)]
    geo_sets = [(), ("d400",), ("two",), ("d400", "two")]
    alarm_atoms = [a for a in ALL_ATOMS_X if FAMILY[a] not in ("geo1", "geo2")]
    c2 = []
    for r_ in (1, 2, 3):
        for combo in itertools.combinations(alarm_atoms, r_):
            if len({FAMILY[a] for a in combo}) < r_:
                continue
            Dm, cm0 = build(combo)
            if cm0.mean() < 0.20:
                continue
            cd = (clear & Dm).sum() / 288.0
            rows = []
            for th in SG:
                t, s = alarm_grid(th)
                a_in = Dm[t, s]
                rows.append((float(th), float(clear[t[a_in], s[a_in]].sum() / cd), detect(t[a_in], s[a_in])))
            okk = [r for r in rows if r[1] <= TARGETS["week"]]
            if not okk:
                continue
            for gs in geo_sets:
                if len(combo) + len(gs) > 3:
                    continue
                cm_ = cm0.copy()
                for a in gs:
                    cm_ &= atom(a)[1]
                if cm_.mean() < 0.20:
                    continue
                b = max(okk, key=lambda r: r[2][cm_].mean())
                c2.append({"atoms": list(combo) + list(gs), "share_coll": float(cm_.mean()), "n": int(cm_.sum()), "th_week_inside": b[0],
                           "fa_rate": b[1], "found": float(b[2][cm_].mean())})
    c2.sort(key=lambda x: -x["found"])
    print("amended rule, top candidates (found share at <= 1 per station-week inside):")
    for x in c2[:15]:
        print("  ", x)
    X2 = c2[0]["atoms"]

    def freeze_domain(atoms):
        Dm, cm_ = build(atoms)
        cv = sweep(Dm, cm_)
        # high precision inside: best event precision with at least 30 (A) / 100 (B) events on discovery
        best = None
        for th in GRID[GRID >= LEVELS["month"][0]]:
            t, s = alarm_grid(th)
            a_in = Dm[t, s]
            e = events(t[a_in], s[a_in], strict_of(t[a_in], s[a_in]))
            nb, hasnb = nbflag(t[a_in], s[a_in], LEVELS["week"][0])
            e2 = events(t[a_in][nb], s[a_in][nb], strict_of(t[a_in][nb], s[a_in][nb]))
            for tag, ee in (("plain", e), ("corroborated", e2)):
                if ee["events"] >= (30 if base == "A" else 100) and (best is None or ee["precision"] > best["precision"]):
                    best = {"th": float(th), "rule": tag, **ee}
        return cv, choose(cv), best
    # X3: which collisions it finds (collision-side description, all alarms; cannot gate): at most three conditions,
    # at least 10% of the collisions and 100 collisions, largest found share at the weekly level
    c3 = []
    for r_ in (1, 2, 3):
        for combo in itertools.combinations(ATOMS_X3, r_):
            if len({FAMILY[a] for a in combo}) < r_:
                continue
            cm_ = np.ones(nC, bool)
            for a in combo:
                cm_ &= atom(a)[1]
            if cm_.mean() < 0.10 or cm_.sum() < 100:
                continue
            c3.append({"atoms": list(combo), "share_coll": float(cm_.mean()), "n": int(cm_.sum()), "found": float(det_all["week"][cm_].mean()),
                       "found_day": float(det_all["day"][cm_].mean())})
    c3.sort(key=lambda x: -x["found"])
    print("X3 candidates (collision-side):")
    for x in c3[:10]:
        print("  ", x)
    X3 = c3[0]["atoms"]
    cvX, thX, best = freeze_domain(X)
    cvX2, thX2, best2 = freeze_domain(X2)
    # per-district thresholds for 1 false alarm per station-week in each district
    cv_d = {int(d_): [] for d_ in np.unique(district)}
    for th in GRID:
        t, s = alarm_list(th, 1)
        cl = clear[t, s]
        for d_ in cv_d:
            m = district == d_
            cv_d[d_].append((float(th), float(cl[m[s]].sum() / max(clear[:, m].sum() / 288.0, 1e-9))))
    th_dist = {}
    for d_, rows in cv_d.items():
        okk = [th for th, r_ in rows if r_ <= TARGETS["week"]]
        th_dist[d_] = float(min(okk)) if okk else float(GRID.max())
    hl.wj(DOM_PATH, {"X": X, "X2": X2, "X3": X3, "X3_text": [TXT[a] for a in X3], "candidates_X3": c3[:40],
                     "Z": Zd, "X_text": [TXT[a] for a in X], "X2_text": [TXT[a] for a in X2], "Z_text": [TXT[a] for a in Zd],
                     "th_inside_X": thX, "hp_inside_X": best, "th_inside_X2": thX2, "hp_inside_X2": best2, "candidates_X2": c2[:40], "curve_X2_disc": cvX2,
                     "th_district": th_dist, "overall_week_rate_disc": float(overall), "candidates_X": cand[:40], "candidates_X_ok": okc[:40],
                     "candidates_Z": zc, "curve_X_disc": cvX})
DOM = json.load(open(DOM_PATH))
X, Zd = DOM["X"], DOM["Z"]
print("X =", X, "| Z =", Zd, flush=True)

# ------------------------------------------------------------------ domain numbers
DmZ, cZ = build(Zd)
R["all"], R["Z"] = {}, {}
for lev in LEVELS:
    t, s = AL[lev]
    R["all"][lev], _ = measure(t, s, None, np.ones(nC, bool))
    R["Z"][lev], _ = measure(t, s, DmZ, cZ, all_alarm_det=det_all[lev])
    print(lev, "all", R["all"][lev]["found"][0], R["all"][lev]["fa_rate"][0], R["all"][lev]["events"]["precision"],
          "| Z", R["Z"][lev]["found_any_alarm"][0], R["Z"][lev]["share_of_collisions"], flush=True)
DMS = {}
for tag in ("X", "X2"):
    atoms = DOM[tag]
    Dm, cD = build(atoms)
    DMS[tag] = (Dm, cD)
    o = {"atoms": atoms, "global": {}, "outside": {}, "reset": {}, "corr": {}}
    for lev in LEVELS:
        t, s = AL[lev]
        o["global"][lev], _ = measure(t, s, Dm, cD, all_alarm_det=det_all[lev])
        o["outside"][lev], _ = measure(t, s, None if Dm.all() else ~Dm, ~cD, all_alarm_det=det_all[lev])
        print(tag, lev, "inside", o["global"][lev]["found"][0], o["global"][lev]["fa_rate"][0], o["global"][lev]["events"]["precision"],
              "| outside (any alarm)", o["outside"][lev]["found_any_alarm"][0], "| coverage", o["global"][lev]["share_of_collisions"],
              o["global"][lev]["share_of_severe"], flush=True)
    for lev, th in DOM["th_inside_" + tag].items():
        if th is None:
            continue
        t, s = alarm_list(th, 1)
        o["reset"][lev], _ = measure(t, s, Dm, cD)
        o["reset"][lev]["th"] = th
        # the complement at the same false-alarm rate: its own curve is not re-set, so read the frozen level there
        print(tag, "re-set", lev, th, o["reset"][lev]["found"], o["reset"][lev]["fa_rate"], o["reset"][lev]["events"]["precision"], flush=True)
    for lev in ("week", "month"):
        t, s = AL[lev]
        a_in = Dm[t, s]
        nb, _ = nbflag(t[a_in], s[a_in], LEVELS["week"][0])
        ti, si = t[a_in][nb], s[a_in][nb]
        det = detect(ti, si)
        o["corr"][lev] = {"found": ci_share(det, cD), "events": events(ti, si, strict_of(ti, si)), "alarms": int(len(ti)),
                          "fa_rate": float(clear[ti, si].sum() / ((clear & Dm).sum() / 288.0))}
    hp = DOM.get("hp_inside_" + tag)
    if hp:
        t, s = alarm_list(hp["th"], 1)
        a_in = Dm[t, s]
        if hp["rule"] == "corroborated":
            nb, _ = nbflag(t[a_in], s[a_in], LEVELS["week"][0])
            a_in[np.nonzero(a_in)[0][~nb]] = False
        ti, si = t[a_in], s[a_in]
        det = detect(ti, si)
        o["hp"] = {"setting": hp, "found_in_domain": ci_share(det, cD), "found_all": ci_share(det, np.ones(nC, bool)), "events": events(ti, si, strict_of(ti, si))}
        print(tag, "high precision", o["hp"]["events"], o["hp"]["found_all"], flush=True)
    o["precision_curve"] = []
    for th in GRID[GRID >= LEVELS["week"][0]][::2]:
        t, s = alarm_list(th, 1)
        a_in = Dm[t, s]
        ti, si = t[a_in], s[a_in]
        e = events(ti, si, strict_of(ti, si))
        det = detect(ti, si)
        o["precision_curve"].append({"th": float(th), "events_per_day": e["per_day"], "precision": e["precision"], "lo": e["lo"], "hi": e["hi"],
                                     "found_all": float(det.mean()), "found_in_domain": float(det[cD].mean())})
    # outside the domain with its threshold re-set on this period's own curve to the same weekly rate (description)
    cvo = sweep(None if Dm.all() else ~Dm, ~cD, GRID[::3])
    o["outside_curve"] = cvo
    o["outside_at_week_rate"] = at_rate(cvo, TARGETS["week"])
    o["outside_at_month_rate"] = at_rate(cvo, TARGETS["month"])
    o["outside_at_day_rate"] = at_rate(cvo, TARGETS["day"])
    print(tag, "outside, own curve at 1/day 1/week 1/month:", o["outside_at_day_rate"], o["outside_at_week_rate"], o["outside_at_month_rate"], flush=True)
    R[tag] = o
R["precision_curve_all"] = []
for th in GRID[GRID >= LEVELS["week"][0]][::2]:
    t, s = alarm_list(th, 1)
    e = events(t, s, strict_of(t, s))
    R["precision_curve_all"].append({"th": float(th), "events_per_day": e["per_day"], "precision": e["precision"], "lo": e["lo"], "hi": e["hi"],
                                     "found_all": float(detect(t, s).mean())})
DmX, cX = DMS["X2"]
c3m = np.ones(nC, bool)
for a_ in DOM["X3"]:
    c3m &= atom(a_)[1]
R["X3"] = {"atoms": DOM["X3"], "n": int(c3m.sum()), "share_of_collisions": float(c3m.mean()),
           "found": {lev: ci_share(det_all[lev], c3m) for lev in LEVELS}, "found_rest": {lev: ci_share(det_all[lev], ~c3m) for lev in LEVELS}}
print("X3", R["X3"], flush=True)

# ------------------------------------------------------------------ fixes (weekly level unless said)
cv_all = sweep(None, np.ones(nC, bool), GRID[::2] if base == "B" else GRID)
R["curve_all"] = cv_all
base_share, base_rate = float(det_all["week"].mean()), float(clear[tw, sw].sum() / clear_day.sum())


def fix(name, t, s, note=""):
    det = detect(t, s)
    cl = clear[t, s]
    fa_d = np.bincount(t[cl] // 288, minlength=D)[:D].astype(float)
    rate, rlo, rhi, _ = boot(np.stack([fa_d, clear_day], 1), lambda x: x[:, 0] / x[:, 1])
    sh = ci_share(det, np.ones(nC, bool))
    dl = daily(dy, D, det.astype(float) - det_all["week"].astype(float), np.ones(nC))
    dd, dlo, dhi, _ = boot(dl, lambda x: x[:, 0] / x[:, 1])
    ev_ = events(t, s, strict_of(t, s))
    r_ = {"name": name, "note": note, "found": sh, "fa_rate": [rate, rlo, rhi], "d_found": [dd, dlo, dhi], "d_rate_rel": rate / base_rate - 1,
          "frozen_curve_at_same_rate": at_rate(cv_all, rate), "found_severe": ci_share(det, severe), "alarms": int(len(t)),
          "alarm_match": float(strict_of(t, s).mean()) if len(t) else np.nan, "event_precision": ev_["precision"], "events_per_day": ev_["per_day"]}
    r_["gain_vs_curve"] = sh[0] - r_["frozen_curve_at_same_rate"]
    print(f"fix {name}: found {sh[0]:.4f} ({dd:+.4f}) rate {rate:.4f} ({r_['d_rate_rel']:+.1%}); frozen curve at that rate {r_['frozen_curve_at_same_rate']:.4f}; "
          f"event precision {ev_['precision']:.3f}", flush=True)
    return r_


F = [fix("frozen detector, weekly level", tw, sw)]
kw = ~worst[sw]
F.append(fix("drop the worst 5% stations", tw[kw], sw[kw], f"{int(worst.sum())} stations of discovery"))
tm, sm = AL["month"]
km = worst[sm]
F.append(fix("worst 5% stations at the monthly threshold", np.r_[tw[kw], tm[km]], np.r_[sw[kw], sm[km]]))
g = ~bott[tw, sw]
F.append(fix("gate: no alarm in a recurring bottleneck hour", tw[g], sw[g]))
g = state[tw, sw] != 3
F.append(fix("gate: no alarm when already congested before", tw[g], sw[g]))
g = ~(bott[tw, sw] & (state[tw, sw] == 3))
F.append(fix("gate: no alarm when congested before in a bottleneck hour", tw[g], sw[g]))
g = DmX[tw, sw]
F.append(fix("show only alarms inside the traffic domain X2 (frozen weekly threshold)", tw[g], sw[g]))
if DOM["th_inside_X2"].get("week") is not None:
    t2, s2 = alarm_list(DOM["th_inside_X2"]["week"], 1)
    g2 = DmX[t2, s2]
    F.append(fix("only inside X2, at its own weekly threshold", t2[g2], s2[g2]))
    go = ~DmX[tm, sm]
    F.append(fix("two tiers: X2 at its own weekly threshold, elsewhere the monthly threshold", np.r_[t2[g2], tm[go]], np.r_[s2[g2], sm[go]]))
nb, hasnb = nbflag(tw, sw, LEVELS["week"][0])
g = nb | ~hasnb
F.append(fix("require a neighbour over the threshold within 15 min", tw[g], sw[g]))
g = (nb | ~hasnb) & ~worst[sw]
F.append(fix("neighbour rule and drop the worst 5% stations", tw[g], sw[g]))
tt, ss = [], []
for d_, th in DOM["th_district"].items():
    t, s = alarm_list(th, 1)
    m = district[s] == int(d_)
    tt.append(t[m])
    ss.append(s[m])
F.append(fix("thresholds per district (1 per station-week in each, set on discovery)", np.concatenate(tt), np.concatenate(ss),
             json.dumps({k: round(v, 3) for k, v in DOM["th_district"].items()})))
R["fixes"] = F

# severity-ranked alert: collisions by the highest score in their window (bands from the frozen thresholds)
ms = C.max_score.values
wk, mo = LEVELS["week"][0], LEVELS["month"][0]
bands = [("under the weekly threshold", -np.inf, wk), ("weekly to monthly", wk, mo), ("monthly to monthly + 1", mo, mo + 1.0), ("above monthly + 1", mo + 1.0, np.inf)]
rows = []
for nm, a, b in bands:
    m = (ms >= a) & (ms < b)
    r_ = {"band": nm, "n": int(m.sum()), "severe": float(severe[m].mean()) if m.any() else np.nan,
          "slow_after90_min": float(5 * C.slow_after90.values[m].mean()) if m.any() else np.nan}
    if base == "B":
        r_["median_duration"] = float(np.nanmedian(C.duration.values[m])) if m.any() else np.nan
        r_["dur60"] = float((C.duration.values[m] >= 60).mean()) if m.any() else np.nan
        r_["queue_after"] = float((C.queue_after.values[m] / np.maximum(C.queue_n.values[m], 1)).mean() * 5) if m.any() else np.nan
    else:
        r_["tow"] = float((C.tow.values[m] == 1).mean()) if m.any() else np.nan
    rows.append(r_)
    print("band", r_, flush=True)
R["severity_bands"] = rows
hl.wj(os.path.join(ROOT, f"domain_{base}_{per}.json"), R)
print("written", flush=True)
