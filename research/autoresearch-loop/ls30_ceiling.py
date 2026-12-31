"""30-second per-lane check, step 2: does the 30-second per-lane data show collisions the 5-minute data hides?
Definitions: plan.md section 6 (fixed before this script produced a number). Output: ls30_ceiling.json, ls30_ceiling.md.
Usage: python ls30_ceiling.py [district]
"""
import glob
import json
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.simplefilter("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
B26 = "../2026-crash-reports/work"
DIST = int(sys.argv[1]) if len(sys.argv) > 1 else 12
T0 = pd.Timestamp("2026-11-01")
HOLIDAYS = {"2026_11_11", "2026_11_26", "2026_11_27"}
PRE, POST = 15, 30
ALPHAS = (0.16, 0.05, 0.01)
NBOOT = 1000

st = pd.read_csv(os.path.join(B26, "stations.csv"))
col0 = int(np.nonzero(st.district.values == DIST)[0][0])
ids = st.id.values[st.district.values == DIST]
nlanes = st.lanes.values[st.district.values == DIST]
cr = pd.read_csv(os.path.join(B26, "crashes.csv"), keep_default_na=False)
pz = np.load(os.path.join(B26, "pairs.npz"))
ci, si = pz["ci"], pz["si"]
m = (si >= col0) & (si < col0 + len(ids))
ci, sj = ci[m], si[m] - col0                                     # station index inside the district

days = sorted(os.path.basename(p)[4:-4] for p in glob.glob(os.path.join(HERE, "raw30", f"d{DIST:02d}_*.npz")))
days = [d for d in days if d not in HOLIDAYS and pd.Timestamp(d.replace("_", "-")).dayofweek < 5]
dnum = np.array([(pd.Timestamp(d.replace("_", "-")) - T0).days for d in days])
ND = len(days)
print("district", DIST, "days", days, flush=True)

tm = cr.tmin.values[ci].astype(float)
cday = np.floor(tm / 1440).astype(int)
keep = np.isin(cday, dnum) & (tm % 1440 >= PRE + 5) & (tm % 1440 <= 1440 - POST - 5)
ci, sj, tm, cday = ci[keep], sj[keep], tm[keep], cday[keep]
used = np.unique(sj)
upos = np.full(len(ids), -1)
upos[used] = np.arange(len(used))
print("crash-station pairs on these days:", len(ci), "crashes:", len(np.unique(ci)), "stations:", len(used), flush=True)

# ---- load: 5-minute (station and lanes) and 30-second per-lane arrays, only the stations that are used
V5 = np.full((ND, 288, len(used)), np.nan, np.float32)
O5, Q5 = V5.copy(), V5.copy()
LV5 = np.full((ND, 288, len(used), 8), np.nan, np.float32)
LF5 = LV5.copy()
F30 = np.full((ND, 2880, len(used), 8), np.nan, np.float16)
O30, S30 = F30.copy(), F30.copy()
for k, d in enumerate(days):
    z = np.load(os.path.join(B26, "day", f"d{DIST:02d}_{d}.npz"))
    zc = pd.Series(np.arange(len(z["ids"])), index=z["ids"]).reindex(ids[used]).values     # day-file column of each station
    gone = ~np.isfinite(zc)                                     # station absent from this day's 5-minute file
    zc = np.where(gone, 0, zc).astype(int)
    ok = (z["obs"][:, zc] >= 50) & ~gone[None, :]
    for A, key in ((V5, "speed"), (O5, "occ"), (Q5, "flow")):
        x = z[key][:, zc].astype(np.float32)
        x[~ok] = np.nan
        A[k] = x
    lobs = z["lane_obs"][:, zc]
    lbit = ((lobs[:, :, None] >> np.arange(8)[None, None, :]) & 1).astype(bool) & ok[:, :, None]
    for A, key in ((LV5, "lane_speed"), (LF5, "lane_flow")):
        x = z[key][:, zc].astype(np.float32)
        x[~lbit] = np.nan
        A[k] = x
    z = np.load(os.path.join(HERE, "raw30", f"d{DIST:02d}_{d}.npz"))
    assert (z["ids"] == ids).all()
    f = z["flow"][:, used].astype(np.float32)
    f[f == 255] = np.nan
    s = z["speed"][:, used].astype(np.float32)
    s[s == 255] = np.nan
    F30[k], O30[k], S30[k] = f, z["occ"][:, used], s
    del z
    print("loaded", d, "30 s filled share", round(float(np.isfinite(f[:, :, 0]).mean()), 3), flush=True)


def loo_median(x, k, skip=()):
    """Median over the days other than k (and skip) along axis 0."""
    idx = [j for j in range(x.shape[0]) if j != k and j not in skip]
    return np.nanmedian(x[idx], 0)


def runs_max(flag, weight):
    """Largest sum of weight over a run of consecutive True in flag (1-D)."""
    best = cur = 0.0
    for f_, w_ in zip(flag.tolist(), weight.tolist()):
        cur = cur + w_ if f_ else 0.0
        if cur > best:
            best = cur
    return best


def smooth(x, w, axis=0):
    """Centred running nan-mean of width w along the axis."""
    x = np.moveaxis(x, axis, 0)
    ok = np.isfinite(x)
    c = np.cumsum(np.where(ok, x, 0.0), 0)
    n = np.cumsum(ok, 0)
    pad = lambda a: np.concatenate([np.zeros((1,) + a.shape[1:]), a], 0)
    c, n = pad(c), pad(n)
    T = x.shape[0]
    lo = np.clip(np.arange(T) - w // 2, 0, T)
    hi = np.clip(np.arange(T) + (w + 1) // 2, 0, T)
    out = (c[hi] - c[lo]) / np.maximum(n[hi] - n[lo], 1)
    out[(n[hi] - n[lo]) == 0] = np.nan
    return np.moveaxis(out, 0, axis)


STATS = ["A2_speed_fall", "B_occ_rise", "C_flow_short", "D_lane_spread5", "E_lane_share5",
         "F_blocked_lane30", "G_stopped30", "H_lane_spread30", "I1_flow_drop30", "I2_occ_jump30", "J_lane_chi30"]
SETS = {"5min_station": STATS[:3], "5min_lanes": STATS[:5], "30s": STATS[5:], "all": STATS}


def stats_one(u, k, g0, g1, a0, a1, usual_days):
    """All statistics for station u on day k; 5-minute steps g0..g1 and 30-second slots a0..a1 (inclusive).
    usual_days: the days that define "usual" (never contains k)."""
    o = {}
    ud = usual_days
    v, oc, q = V5[k, g0:g1 + 1, u], O5[k, g0:g1 + 1, u], Q5[k, g0:g1 + 1, u]
    if np.isfinite(v).sum() < 6:
        return None
    uv, uo, uq = (np.nanmedian(A[ud, g0:g1 + 1, u], 0) for A in (V5, O5, Q5))
    if np.isfinite(uv).sum() < 6 or (np.isfinite(V5[ud, g0:g1 + 1, u]).sum(0) >= 3).sum() < 6:
        return None
    o["A2_speed_fall"] = np.nanmax(1.0 - v / uv)
    o["B_occ_rise"] = np.nanmax((oc - uo) / (uo + 0.02))
    o["C_flow_short"] = np.nanmax((uq - q) / np.sqrt(uq + 1.0))
    lv, lf = LV5[k, g0:g1 + 1, u], LF5[k, g0:g1 + 1, u]                    # (steps, 8)
    nl = np.isfinite(lv).sum(1)
    spread = np.where(nl >= 2, np.nanmax(lv, 1) - np.nanmin(lv, 1), np.nan)
    ulv = LV5[ud, g0:g1 + 1, u]
    uspread = np.nanmedian(np.where(np.isfinite(ulv).sum(2) >= 2, np.nanmax(ulv, 2) - np.nanmin(ulv, 2), np.nan), 0)
    o["D_lane_spread5"] = np.nanmax(spread - uspread) if np.isfinite(spread - uspread).any() else np.nan
    tot = np.nansum(lf, 1)
    ulf = LF5[ud, g0:g1 + 1, u]
    ush = np.nanmedian(ulf / np.nansum(ulf, 2, keepdims=True), 0)           # usual share of each lane
    e = (ush * tot[:, None] - lf) / np.sqrt(ush * tot[:, None] + 1.0)
    o["E_lane_share5"] = np.nanmax(e) if np.isfinite(e).any() and (np.isfinite(lf).sum(1) >= 2).any() else np.nan
    # ---- 30 seconds, per lane
    f, oc30, s30 = (A_[k, a0:a1 + 1, u].astype(np.float32) for A_ in (F30, O30, S30))    # (slots, 8)
    lanes = np.nonzero(np.isfinite(f).mean(0) >= 0.5)[0]
    if len(lanes) == 0 or np.isfinite(f[:, lanes[0]]).mean() < 0.6:
        return None
    lam = np.nanmean(LAM[ud, a0:a1 + 1, u].astype(np.float32), 0)                           # usual vehicles per slot and lane
    F = G = np.nan
    if len(lanes) >= 2:
        F = G = 0.0
        tot30 = np.nansum(f[:, lanes], 1)
        for l in lanes:
            others = tot30 - np.nan_to_num(f[:, l])
            zero = (f[:, l] == 0) & (others > 0)                            # zero here while the others carry flow
            F = max(F, runs_max(zero | ((f[:, l] == 0) & np.r_[False, zero[:-1]]), np.nan_to_num(lam[:, l])))
            omin = np.nanmin(np.where(np.arange(8)[None, :] == l, np.nan, oc30)[:, lanes], 1)
            G = max(G, runs_max((oc30[:, l] >= 0.5) & (omin < 0.15), np.ones(len(f))))
    o["F_blocked_lane30"], o["G_stopped30"] = F, G
    sv = np.where((f > 0) & np.isfinite(s30), s30, np.nan)
    sv = 0.5 * (sv[1:] + sv[:-1])
    sp = np.where(np.isfinite(sv).sum(1) >= 2, np.nanmax(sv, 1) - np.nanmin(sv, 1), np.nan)
    o["H_lane_spread30"] = np.nanmax(sp) if np.isfinite(sp).any() else np.nan
    # sharp onset: 1 minute against the 5 minutes before (needs 10 slots of lead: taken from before the window)
    b0 = max(a0 - 10, 0)
    fb = F30[k, b0:a1 + 1, u][:, lanes].astype(np.float32)
    ft = np.nansum(fb, 1)
    ft[np.isfinite(fb).sum(1) == 0] = np.nan
    om = np.nanmean(O30[k, b0:a1 + 1, u][:, lanes].astype(np.float32), 1)
    I1 = I2 = np.nan
    if len(ft) > 14:
        cur = ft[10:-1] + ft[11:]
        prev = np.stack([ft[j:len(ft) - 11 + j] for j in range(10)]).mean(0) * 2.0
        z1 = (prev - cur) / np.sqrt(prev + 1.0)
        curo = 0.5 * (om[10:-1] + om[11:])
        prevo = np.stack([om[j:len(om) - 11 + j] for j in range(10)]).mean(0)
        z2 = curo - prevo
        I1 = np.nanmax(z1) if np.isfinite(z1).any() else np.nan
        I2 = np.nanmax(z2) if np.isfinite(z2).any() else np.nan
    o["I1_flow_drop30"], o["I2_occ_jump30"] = I1, I2
    J = np.nan
    if len(lanes) >= 2:
        c4 = sum(np.nan_to_num(f[j:len(f) - 3 + j][:, lanes]) for j in range(4))          # 2-minute counts
        pi = np.nansum(lam[:, lanes], 0)
        pi = pi / max(pi.sum(), 1e-9)
        C = c4.sum(1, keepdims=True)
        chi = ((c4 - C * pi) ** 2 / (C * pi + 0.5)).sum(1)
        J = float(chi.max())
    o["J_lane_chi30"] = J
    return o


# usual vehicles per 30-second slot and lane: 5-minute running mean of each day (averaged over other days later)
LAM = np.stack([smooth(F30[k].astype(np.float32), 10, 0).astype(np.float16) for k in range(ND)])

# crashes known at each station (to keep placebo windows free of recorded crashes)
crash_at = {}
for c_, s_, t_ in zip(ci, sj, tm):
    crash_at.setdefault(int(s_), []).append(t_)
allp = pz["ci"], pz["si"] - col0
tm_all = cr.tmin.values[allp[0]].astype(float)
for c_, s_, t_ in zip(allp[0], allp[1], tm_all):
    if 0 <= s_ < len(ids):
        crash_at.setdefault(int(s_), []).append(t_)

rows = []                                              # one row per (crash, station, day): event day or placebo
for n_, (c_, s_, t_) in enumerate(zip(ci, sj, tm)):
    if n_ % 200 == 0:
        print("pair", n_, "of", len(ci), flush=True)
    u = upos[s_]
    k = int(np.nonzero(dnum == int(t_ // 1440))[0][0])
    tod = t_ % 1440
    g0, g1 = int(np.ceil((tod - PRE) / 5.0)) - 1, int(np.floor((tod + POST) / 5.0)) - 1
    a0, a1 = int((tod - PRE) * 2), int((tod + POST) * 2) - 1
    ev = stats_one(u, k, g0, g1, a0, a1, [j for j in range(ND) if j != k])
    if ev is None:
        continue
    rows.append(dict(crash=int(c_), st=int(s_), day=k, event=1, **ev))
    for p in range(ND):
        if p == k:
            continue
        tp = dnum[p] * 1440 + tod
        if any(abs(x - tp) <= 90 for x in crash_at.get(int(s_), ())):
            continue
        pl = stats_one(u, p, g0, g1, a0, a1, [j for j in range(ND) if j not in (k, p)])
        if pl is not None:
            rows.append(dict(crash=int(c_), st=int(s_), day=p, event=0, **pl))
R = pd.DataFrame(rows)
# window-level statistics without a per-step usual: subtract the median of the same statistic on the placebo days
for nme in ("F_blocked_lane30", "G_stopped30", "H_lane_spread30", "I1_flow_drop30", "I2_occ_jump30", "J_lane_chi30"):
    med = R[R.event == 0].groupby(["crash", "st"])[nme].median().rename("med")
    R = R.join(med, on=["crash", "st"])
    R[nme] = R[nme] - R["med"].fillna(0.0)
    R = R.drop(columns="med")
# unit = collision x day: best of its stations
E = R.groupby(["crash", "day", "event"], as_index=False)[STATS].max()
E = E[E.crash.isin(E.crash[E.event == 1])]
has_pl = E[E.event == 0].groupby("crash").size()
E = E[E.crash.isin(has_pl.index[has_pl >= 3])].reset_index(drop=True)
nC = int((E.event == 1).sum())
print("collisions with data both ways and at least 3 placebo days:", nC, "placebo windows:", int((E.event == 0).sum()), flush=True)

rng = np.random.default_rng(5)
crashes = E.crash[E.event == 1].values
gidx = {c_: np.nonzero(E.crash.values == c_)[0] for c_ in crashes}
BOOT = [np.concatenate([gidx[c_] for c_ in rng.choice(crashes, len(crashes))]) for _ in range(NBOOT)]


def visible(score, ev, alpha):
    pl = score[ev == 0]
    thr = np.quantile(pl, 1.0 - alpha)
    return float((score[ev == 1] > thr).mean()), float((pl > thr).mean())


def auc(score, ev):
    from scipy.stats import rankdata
    r = rankdata(score)
    n1, n0 = (ev == 1).sum(), (ev == 0).sum()
    return float((r[ev == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def line(score):
    ev = E.event.values
    s = np.where(np.isfinite(score), score, np.nanmedian(score[ev == 0]))
    o = {"auc": auc(s, ev)}
    for a in ALPHAS:
        share, got = visible(s, ev, a)
        bs = [visible(s[b], ev[b], a)[0] for b in BOOT[:300]]
        o[f"vis@{a}"] = share
        o[f"placebo@{a}"] = got
        o[f"ci@{a}"] = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    return o, s


def combined(cols):
    """Out-of-fold logistic score of a set of statistics (folds by collision)."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GroupKFold
    from sklearn.preprocessing import QuantileTransformer
    X = E[cols].values.astype(float)
    ev = E.event.values
    out = np.zeros(len(E))
    for tr, te in GroupKFold(5).split(X, ev, E.crash.values):
        med = np.nanmedian(X[tr][ev[tr] == 0], 0)
        med = np.where(np.isfinite(med), med, 0.0)
        Xtr, Xte = np.where(np.isfinite(X[tr]), X[tr], med), np.where(np.isfinite(X[te]), X[te], med)
        qt = QuantileTransformer(n_quantiles=200, output_distribution="normal", random_state=0).fit(Xtr)
        lr = LogisticRegression(C=1.0, max_iter=500).fit(qt.transform(Xtr), ev[tr])
        out[te] = lr.decision_function(qt.transform(Xte))
    return out


res = {"district": DIST, "days": days, "collisions": nC, "placebo_windows": int((E.event == 0).sum()), "single": {}, "sets": {}}
ev = E.event.values
old = (E["A2_speed_fall"].values >= 0.2)
res["old_rule"] = {"collisions": float(old[ev == 1].mean()), "placebo": float(old[ev == 0].mean())}
keepscore = {}
for nme in STATS:
    res["single"][nme], keepscore[nme] = line(E[nme].values.astype(float))
for nme, cols in SETS.items():
    res["sets"][nme], keepscore["set_" + nme] = line(combined(cols))
# paired difference, all against 5-minute (station + lanes), at each placebo level
for a in ALPHAS:
    d = []
    for b in BOOT:
        d.append(visible(keepscore["set_all"][b], ev[b], a)[0] - visible(keepscore["set_5min_lanes"][b], ev[b], a)[0])
    res[f"all_minus_5min@{a}"] = {"diff": res["sets"]["all"][f"vis@{a}"] - res["sets"]["5min_lanes"][f"vis@{a}"],
                                  "ci": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]}
    d = []
    for b in BOOT:
        d.append(visible(keepscore["set_all"][b], ev[b], a)[0] - visible(keepscore["set_5min_station"][b], ev[b], a)[0])
    res[f"all_minus_5min_station@{a}"] = {"diff": res["sets"]["all"][f"vis@{a}"] - res["sets"]["5min_station"][f"vis@{a}"],
                                          "ci": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]}
# collisions invisible to every single 5-minute statistic at 5% placebo that some 30-second statistic shows
a = 0.05
vis5 = np.zeros(len(E), bool)
for nme in STATS[:5]:
    s = keepscore[nme]
    vis5 |= s > np.quantile(s[ev == 0], 1 - a)
vis30 = np.zeros(len(E), bool)
for nme in STATS[5:]:
    s = keepscore[nme]
    vis30 |= s > np.quantile(s[ev == 0], 1 - a)
res["any_single@0.05"] = {"5min_any_collisions": float(vis5[ev == 1].mean()), "5min_any_placebo": float(vis5[ev == 0].mean()),
                          "30s_any_collisions": float(vis30[ev == 1].mean()), "30s_any_placebo": float(vis30[ev == 0].mean()),
                          "hidden_from_5min_seen_by_30s_collisions": float((vis30 & ~vis5)[ev == 1].mean()),
                          "hidden_from_5min_seen_by_30s_placebo": float((vis30 & ~vis5)[ev == 0].mean())}
with open(os.path.join(HERE, f"ls30_ceiling_d{DIST:02d}.json"), "w", encoding="utf-8", newline="\n") as f:
    json.dump(res, f, indent=1)

L = [f"# 30-second per-lane data against 5-minute data: district {DIST}, {len(days)} midweek days of November 2026", "",
     f"Collisions with data both ways: **{nC}**; placebo windows (same stations and clock, other days, no recorded crash): {res['placebo_windows']}.",
     f"Old ceiling rule (speed 20% under usual at a near station, 5-minute data): collisions {100 * res['old_rule']['collisions']:.1f}%, placebo {100 * res['old_rule']['placebo']:.1f}%.", "",
     "Share of collisions visible when the threshold lets through 16% / 5% / 1% of placebo windows (95% interval over collisions):", "",
     "| statistic | data | AUC | visible at 16% | at 5% | at 1% |", "|---|---|---|---|---|---|"]


def fmt(o, a):
    return f"{100 * o[f'vis@{a}']:.1f}% ({100 * o[f'ci@{a}'][0]:.0f}-{100 * o[f'ci@{a}'][1]:.0f})"


for nme in STATS:
    o = res["single"][nme]
    L.append(f"| {nme} | {'30 s lanes' if nme.endswith('30') else ('5 min lanes' if nme.endswith('5') else '5 min station')} | {o['auc']:.3f} | {fmt(o, 0.16)} | {fmt(o, 0.05)} | {fmt(o, 0.01)} |")
for nme in SETS:
    o = res["sets"][nme]
    L.append(f"| **combined: {nme}** | logistic, out of fold | {o['auc']:.3f} | {fmt(o, 0.16)} | {fmt(o, 0.05)} | {fmt(o, 0.01)} |")
L += ["", "Paired difference, all statistics minus the 5-minute ones (station + lanes), points (95% interval):", ""]
for a in ALPHAS:
    x, y = res[f"all_minus_5min@{a}"], res[f"all_minus_5min_station@{a}"]
    L.append(f"- at {int(100 * a)}% placebo: {100 * x['diff']:+.1f} ({100 * x['ci'][0]:+.1f} to {100 * x['ci'][1]:+.1f}); against 5-minute station only: {100 * y['diff']:+.1f} ({100 * y['ci'][0]:+.1f} to {100 * y['ci'][1]:+.1f})")
x = res["any_single@0.05"]
L += ["", f"Any single 5-minute statistic over its 5% placebo threshold: collisions {100 * x['5min_any_collisions']:.1f}%, placebo {100 * x['5min_any_placebo']:.1f}%. "
      f"Any single 30-second statistic: collisions {100 * x['30s_any_collisions']:.1f}%, placebo {100 * x['30s_any_placebo']:.1f}%. "
      f"Hidden from every 5-minute statistic but shown by a 30-second one: collisions {100 * x['hidden_from_5min_seen_by_30s_collisions']:.1f}%, placebo {100 * x['hidden_from_5min_seen_by_30s_placebo']:.1f}%."]
with open(os.path.join(HERE, f"ls30_ceiling_d{DIST:02d}.md"), "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(L) + "\n")
print("\n".join(L))
