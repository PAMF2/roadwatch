"""Headline of round two, recomputed with my own code: saved per-step scores + frozen thresholds from the research
folder; stations, measuring flags, crash matching, alarms and every measure rebuilt here.
python headline.py  -> work/headline.json"""
import json, sys
import numpy as np, pandas as pd
from aud import *
from crashes import pairs

LEAD, QUIET = 24, 6
S9 = stations_from_xml()
RS = pd.read_csv(RES + "/work/stations.csv")
assert len(S9) == len(RS) == 10081 and (S9.id.values == RS.id.values).all(), "column order differs from my station table"
for c in ("district", "fwy", "abs_pm"):
    assert (S9[c].values == RS[c].values).all(), c
assert (S9["dir"].values == RS["dir"].values).all()
print("station table: my parse = stations.csv on id, district, route, direction, postmile; lat/lon max diff",
      float(np.nanmax(np.abs(S9.lat.values - RS.lat.values))), float(np.nanmax(np.abs(S9.lon.values - RS.lon.values))))
DISTS = SIX if "--nine" not in sys.argv else ALL9
OBS_SRC = "theirs" if ("--theirobs" in sys.argv or DISTS != SIX) else "mine"
cols = np.nonzero(S9.district.isin(DISTS).values)[0]
St = S9.iloc[cols].reset_index(drop=True)
nS, nT = len(St), I1 - I0

# ---------------- measuring flags
their_obs = rd("obs", I0, I1, np.uint8, cols=cols)
if OBS_SRC == "mine":
    obs = np.concatenate([np.load(f"{W}/myobs_d{d:02d}.npy") for d in SIX], 1)
    assert obs.shape == their_obs.shape
    norow = obs == 255
    print("my % observed from the raw files vs obs.dat: cells", obs.size, "no row in raw file", int(norow.sum()),
          "different values", int((obs != their_obs)[~norow].sum()), "their value where no raw row: max", int(their_obs[norow].max()) if norow.any() else None)
    obs = np.where(norow, 0, obs)
else:
    obs = their_obs
meas = obs >= 50
print("stations", nS, "measuring at least once", int(meas.any(0).sum()), "measuring station-days per day", round(meas.sum() / 288 / 14, 1))

# ---------------- crashes, pairs, buffer
C = pd.read_pickle(W + "/my_crashes.pkl")
tc_all = C.tmin.values.astype(float)
ci, si, dd = pairs(C, St, 800.0, True)
in_span = (tc_all[ci] >= I0 * 5) & (tc_all[ci] < I1 * 5)
ci, si, dd = ci[in_span], si[in_span], dd[in_span]
n_near = len(np.unique(ci))


def win(tc, pre=5, post=30):
    """Local steps (0 = first step of 1 Dec) whose alarm time 5*(i+1) is in [tc-pre, tc+post]; -1 padded."""
    lo = np.ceil((tc - pre) / 5.0).astype(int) - 1
    hi = np.floor((tc + post) / 5.0).astype(int) - 1
    n = int((hi - lo).max()) + 1
    Wn = lo[:, None] + np.arange(n)[None]
    ok = (Wn <= hi[:, None]) & (Wn >= I0) & (Wn < I1)
    return np.where(ok, Wn - I0, 0), ok


Wp, okp = win(tc_all[ci])
nmeas = (meas[Wp, si[:, None]] & okp).sum(1)

# buffer: any crash with coordinates within 3 km and 90 min of the alarm time
Bf = np.zeros((nT, nS), bool)
ca = np.nonzero(C.in_ca.values & (tc_all >= I0 * 5 - 100) & (tc_all <= I1 * 5 + 100))[0]
Cb = C.iloc[ca].reset_index(drop=True)
Cb = Cb.assign(route=1, cdir="")
bi, bs, _ = pairs(Cb.assign(in_ca=True), St, 3000.0, False)
tb = Cb.tmin.values.astype(float)[bi]
blo = np.maximum(np.ceil((tb - 90) / 5.0).astype(int) - 1 - I0, 0)
bhi = np.minimum(np.floor((tb + 90) / 5.0).astype(int) - 1 - I0, nT - 1)
for s, a, b in zip(bs, blo, bhi):
    if a <= b:
        Bf[a:b + 1, s] = True
their_buf = rd("buffer", I0, I1, bool, cols=cols)
print("buffer cells: mine", int(Bf.sum()), "theirs", int(their_buf.sum()), "different", int((Bf != their_buf).sum()))
clear = meas & ~Bf
clear_days = clear.sum() / 288.0
meas_days = meas.sum() / 288.0


def onsets(Sc, th, k):
    F = Sc >= th
    if k == 2:
        F2 = F.copy(); F2[1:] &= F[:-1]; F2[0] = False; F = F2
    c = np.cumsum(F, 0, dtype=np.int32)
    prev = np.zeros_like(c)                      # flags in the QUIET steps before
    prev[1:] = c[:-1]
    prev[QUIET + 1:] -= c[:-QUIET - 1]
    return (F & (prev == 0))[LEAD:]


def evaluate(on, min_meas=4, pre=5, post=30, sel_pairs=None):
    keep = nmeas >= min_meas
    if sel_pairs is not None:
        keep &= sel_pairs
    pc, ps, ptc = ci[keep], si[keep], tc_all[ci[keep]]
    cids = np.unique(pc)
    Wn, ok = win(ptc, pre, post)
    X = on[Wn, ps[:, None]] & ok
    hit = X.any(1)
    det = np.zeros(len(C), bool); det[pc[hit]] = True
    first = np.where(hit, Wn[np.arange(len(pc)), X.argmax(1)] + I0, -1)
    delay = np.where(hit, (first + 1) * 5.0 - ptc, np.inf)
    dmin = np.full(len(C), np.inf); np.minimum.at(dmin, pc, delay)
    detecting = np.zeros_like(on); r, c = np.nonzero(X); detecting[Wn[r, c], ps[r]] = True
    return dict(cids=cids, det=det[cids], delay=dmin[cids], n_detecting=int(detecting.sum()), pairs=(pc, ps, ptc))


def moved(on, pc, ps, ptc, cids, shifts_min, need_inside=True, pre=5, post=30):
    """No-skill: the same alarms against the collisions moved in time. Mean over collisions of the mean over valid moves."""
    num = np.zeros(len(C)); den = np.zeros(len(C))
    for sh in shifts_min:
        t2 = ptc + sh
        inside = (t2 - pre - 5 >= I0 * 5) & (t2 + post <= I1 * 5)
        Wn, ok = win(t2, pre, post)
        v = inside & ((meas[Wn, ps[:, None]] & ok).sum(1) >= 4)
        h = (on[Wn, ps[:, None]] & ok).any(1) & v
        okc = np.zeros(len(C), bool); okc[pc[v]] = True
        hc = np.zeros(len(C), bool); hc[pc[h]] = True
        num += hc; den += okc
    m = den[cids] > 0
    return float((num[cids][m] / den[cids][m]).mean()) if m.any() else None, int(m.sum())


F = json.load(open(RES + "/frozen2.json"))
DET = {"NEW": ("NEW2", F["new"]["levels"]), "GB17": ("GB17", F["comparators"]["GB17"]["levels"]),
       "PF17": ("PF17", F["comparators"]["PF17"]["levels"]), "R1": ("R1", F["comparators"]["R1"]["levels"]),
       "R2": ("R2", F["comparators"]["R2"]["levels"]), "CA": ("CA", F["comparators"]["CA"]["levels"])}
if "--only-new" in sys.argv:
    DET = {"NEW": DET["NEW"]}
out = {"districts": DISTS, "obs_source": OBS_SRC, "stations": nS, "collisions_near": n_near,
       "clear_days": clear_days, "meas_days": meas_days, "det": {}}
rng = np.random.default_rng(1)
for name, (store, lv) in DET.items():
    Sc = rd("sc_" + store, I0 - LEAD, I1, np.float32, cols=cols)
    scored = np.isfinite(Sc[LEAD:])
    out["det"][name] = {"scored_not_measuring": int((scored & ~meas).sum()),
                        "measuring_not_scored_share": float((meas & ~scored).sum() / meas.sum())}
    for t in ("day", "week", "month"):
        th, k = lv[t]["th"], lv[t]["k"]
        on = onsets(Sc, th, k)
        e = evaluate(on)
        nC = len(e["cids"]); det = e["det"]
        n_on = int(on.sum()); n_false = int((on & clear).sum())
        pc, ps, ptc = e["pairs"]
        bw, nbw = moved(on, pc, ps, ptc, e["cids"], [x * 1440 for x in (-21, -14, -7, 7, 14, 21)])
        r = dict(th=th, k=k, in_range=nC, detected=int(det.sum()), share=float(det.mean()), alarms=n_on, false=n_false,
                 fa_rate=n_false / clear_days, detecting_alarms=e["n_detecting"],
                 alarms_detecting_share=e["n_detecting"] / max(n_on, 1),
                 strict_rate=(n_on - e["n_detecting"]) / meas_days, no_skill_other_weeks=bw, n_other_weeks=nbw,
                 median_delay=float(np.median(e["delay"][det])) if det.any() else None,
                 alarms_on_not_measuring=int((on & ~meas).sum()))
        # day bootstrap of the share (my own, 2000 resamples of the 14 days)
        gday = (C.tmin.values[e["cids"]] // 1440 - D0).astype(int)
        sx = np.bincount(gday, det, 14); sn = np.bincount(gday, None, 14)
        w = rng.multinomial(14, np.full(14, 1 / 14), 2000)
        r["ci_day"] = [float(v) for v in np.percentile((w @ sx) / np.maximum(w @ sn, 1), [2.5, 97.5])]
        if name == "NEW":
            # extra no-skill moves that keep the place: the day before/after; the same day, earlier
            r["no_skill_plus_minus_1_day"] = moved(on, pc, ps, ptc, e["cids"], [-1440, 1440])
            for mins in (45, 60, 120, 180):
                r[f"no_skill_same_day_{mins}min_earlier"] = moved(on, pc, ps, ptc, e["cids"], [-mins])
            r["no_skill_same_day_60min_later"] = moved(on, pc, ps, ptc, e["cids"], [60])
            # sensitivity to the definitions
            e2 = evaluate(on, pre=0)
            r["share_alarm_not_before_recorded_time"] = float(e2["det"].mean())
            e3 = evaluate(on, min_meas=1)
            r["in_range_any_measuring_step"] = len(e3["cids"]); r["share_any_measuring_step"] = float(e3["det"].mean())
            sc_days = (scored & ~Bf).sum() / 288.0
            r["fa_rate_per_scorable_clear_station_day"] = n_false / sc_days
            r["delay_hist"] = {str(int(v)): int(c) for v, c in zip(*np.unique(np.floor(e["delay"][det] / 5) * 5, return_counts=True))}
            sd = St.district.values
            near_d = {}
            o = np.lexsort((dd[nmeas >= 4], pc))
            firstp = np.r_[True, pc[o][1:] != pc[o][:-1]]
            cd = dict(zip(pc[o][firstp], sd[ps[o][firstp]]))
            dist_of = np.array([cd[c] for c in e["cids"]])
            r["by_district"] = {int(d): dict(n=int((dist_of == d).sum()), share=float(det[dist_of == d].mean()),
                                             fa_rate=float((on & clear)[:, sd == d].sum() / (clear[:, sd == d].sum() / 288)),
                                             alarms_per_day=float(on[:, sd == d].sum() / 14))
                                for d in DISTS}
            r["false_per_day"] = (on & clear).reshape(14, 288, nS).sum((1, 2)).tolist()
            r["fa_rate_by_day"] = ((on & clear).reshape(14, 288, nS).sum((1, 2)) / (clear.reshape(14, 288, nS).sum((1, 2)) / 288)).round(4).tolist()
            fs = (on & clear).sum(0); r["share_of_false_alarms_from_top_5pct_stations"] = float(np.sort(fs)[::-1][:max(1, int(0.05 * (meas.any(0).sum())))].sum() / max(fs.sum(), 1))
            np.save(f"{W}/on_{t}_{'six' if DISTS == SIX else 'nine'}.npy", on)
            np.save(f"{W}/detcids_{t}.npy", np.c_[e["cids"], det])
        out["det"][name][t] = r
        print(name, t, {k_: (round(v, 4) if isinstance(v, float) else v) for k_, v in r.items() if k_ not in ("by_district", "delay_hist", "false_per_day", "fa_rate_by_day")}, flush=True)
    del Sc
tag = ("six" if DISTS == SIX else "nine") + ("_theirobs" if OBS_SRC == "theirs" and DISTS == SIX else "")
wtext(f"{W}/headline_{tag}.json", json.dumps(out, indent=1))
