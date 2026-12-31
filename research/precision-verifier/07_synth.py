"""Step 4: synthetic incidents injected into incident-free corridor windows of the train span (plan.md 3.4).

  python 07_synth.py gen [v]     sites, simulation, work/syn_{V,O,Q}.f16, syn_sid.npy, syn_mask.npy, syn_sites.csv
  python 07_synth.py score       cross-fit first stage on the changed cells -> work/score_syn.f16
  (python 05_features.py syn     candidate steps inside the changed cells)
  python 07_synth.py label       exact labels of the synthetic candidate steps -> work/syn_labels.npz
  python 07_synth.py realism     classifier synthetic against real positive steps (out of fold)
  (python 07b_synth_eval.py      real + synthetic against real only, on REAL November -> synth.md)

Physics (v = generator version; 2 = after the one fix allowed by the plan, see GEN below):
a capacity drop at a point x0 downstream of station s_b from minute m0 for D minutes; demand A = the measured
flow at s_b; queue N by vehicle conservation each minute; triangular flow-density relation per station from its
own earlier week (free speed vf, capacity qc, wave speed w, jam density kj = kc + qc / w); the back of the queue
is where the stored vehicles end (shock speed = (A - out) / (kq - ka), in the station's own densities); after
clearance a recovery wave moves upstream at w and the queue discharges at capacity; downstream stations get
the flow ratio out / A after the free-flow travel time. Minute values are averaged to 5 minutes."""
import os
import sys
import time

import numpy as np
import pandas as pd

from pc import (ROOT, WORK, DAY, WEEK, N, CUT, KC, M, SPANS, THREADS, SynWorld, Truth, World, corridor, score_mm, sensors,
                write_json, write_text)

# Version 2 is the one fix the plan allows, made after the realism check of version 1 (AUC 0.999): its speed
# falls were far too abrupt and deep (largest 5-minute fall: median 30 mph against 5 mph at real collisions) and
# its background too quiet (no candidate step before, against 5 in the last 2 hours at real collisions). So:
# capacity loss skewed to mild (0.05 + 0.9 x Beta(1, 4); a blocked shoulder or lane is the usual case), the loss
# builds up over 3-15 minutes, and windows with earlier candidate steps are allowed (rows that were candidates
# already in the real data are not used).
GEN = {1: dict(noise_v=0.06, noise_q=0.08, noise_o=0.10, quiet=True, ramp=(1, 1), beta=None, per_day=110),
       2: dict(noise_v=0.06, noise_q=0.08, noise_o=0.10, quiet=False, ramp=(3, 15), beta=(1.0, 4.0), per_day=200)}
HORIZON = 36               # steps simulated after the onset step (3 hours)
MI3 = 3.0 / 1.609344


def pct_sorted(x, q, min_n=DAY):
    x = np.sort(x, 0)
    cnt = np.isfinite(x).sum(0)
    out = x[np.floor(q * np.maximum(cnt - 1, 0)).astype(int), np.arange(x.shape[1])]
    out[cnt < min_n] = np.nan
    return out


def flow_density(w, a):
    """Per-station relation from the 7 days before step a: vf mph, qc veh/5 min, wave mph, kj veh/mile,
    occ = occupancy per unit density."""
    V, Q, O = (w.blk(k, a - WEEK, a) for k in ("V", "Q", "O"))
    with np.errstate(invalid="ignore", divide="ignore"):
        vf = pct_sorted(V, 0.85)
        qc = pct_sorted(Q, 0.975)
        k = Q * 12.0 / V
        k[~(Q > 0)] = np.nan
        occ = pct_sorted(O / k, 0.5)
        kc = qc * 12.0 / vf
        wc = (qc * 12.0 - Q * 12.0) / (k - kc)
        wc[~((V < 0.6 * vf) & (k > 1.2 * kc))] = np.nan
        wave = pct_sorted(wc, 0.5, 30)
    wave = np.where(np.isfinite(wave) & (wave >= 6) & (wave <= 25), wave, 12.5).astype(np.float32)
    return {"vf": vf, "qc": qc, "wave": wave, "kc": kc, "kj": kc + qc * 12.0 / wave, "occ": occ}


def simulate(A, cb, vf, kj, wave, m0, D, loss, ramp=1):
    """Minute series: out flow (veh/min), queue length L (miles upstream of the point), recovery front Lr,
    stored vehicles, the flow the queue moves at (reduced capacity), clearance minute."""
    n = len(A)
    out, L, Lr, Nq = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)
    Nv = 0.0
    mc = m0 + D
    kc = cb * 60.0 / vf
    mins = np.arange(n)
    q_inc = cb * (1.0 - loss * np.clip((mins - m0 + 1) / float(ramp), 0.0, 1.0))
    q_inc[mins >= mc] = q_inc[mc - 1]                           # the queue left behind keeps its last state
    kqs = np.maximum(kj - q_inc * 60.0 / wave, kc)
    for m in range(n):
        kq = kqs[m]
        cap = q_inc[m] if m0 <= m < mc else cb
        o = min(cap, Nv + A[m]) if m >= m0 else A[m]
        Nv = max(Nv + A[m] - o, 0.0)
        out[m], Nq[m] = o, Nv
        if Nv <= 1e-6:
            continue
        ka = A[m] * 60.0 / vf
        if m < mc:
            L[m] = Nv / max(kq - ka, 5.0)
        else:
            lr = wave * (m - mc + 1) / 60.0
            ncap = max(kc - ka, 1.0) * lr
            if Nv > ncap:
                L[m] = lr + (Nv - ncap) / max(kq - ka, 5.0)
                Lr[m] = lr
            else:
                L[m] = Nv / max(kc - ka, 1.0)
                Lr[m] = L[m]
    return out, L, Lr, Nq, q_inc, mc


def gen(version=1):
    P = GEN[version]
    rng = np.random.default_rng(100 + version)
    _, g0, g1 = SPANS["train"]
    T = g1 - g0
    w = World("xt")
    s = sensors()
    C, Dm = corridor(s)
    truth = Truth()
    S = score_mm("train")
    real = {k: w.mm(k)[g0:g1] for k in ("V", "O", "Q")}                             # mapped, read only
    syn = {k: np.array(real[k]) for k in real}                                      # float16 copies, 198 MB each
    PQ = w.mm("PQ")
    sid = np.full((T, N), -1, np.int16)
    used = np.zeros((T, N), bool)
    alive = np.load(os.path.join(WORK, "alive_train.npy"))
    elig = np.nonzero(alive & (C[:, KC - 3] >= 0) & (C[:, KC + 2] >= 0))[0]
    sites = []
    stats = {"tried": 0, "incident_near": 0, "candidates": 0, "overlap": 0, "data": 0}
    fd = None
    t0 = time.time()
    for day in range(T // DAY):
        a = g0 + day * DAY
        if day % 7 == 0:
            fd = flow_density(w, a)
        done = 0
        tries = 0
        while done < P["per_day"] and tries < P["per_day"] * 12:
            tries += 1
            stats["tried"] += 1
            sb = int(rng.choice(elig))
            gon = a + int(rng.integers(0, DAY))
            lo, hi = gon - 24, gon + HORIZON + 12
            if lo < g0 or hi > g1:
                continue
            cor = C[sb]
            cc = cor[cor >= 0]
            wide = np.unique(np.r_[cc, C[cor[0] if cor[0] >= 0 else sb], C[cor[-1] if cor[-1] >= 0 else sb]])
            wide = wide[wide >= 0]
            if used[lo - g0:hi - g0][:, wide].any():
                stats["overlap"] += 1
                continue
            t_on = int(w.e_min + 5 * gon)
            if truth.has("pm10", np.array([sb]), np.array([t_on]), -180, 240)[0]:
                stats["incident_near"] += 1
                continue
            if P["quiet"] and (np.asarray(S[lo - g0:gon + HORIZON - g0][:, cc], np.float32) >= CUT).any():
                stats["candidates"] += 1
                continue
            Qb = real["Q"][gon - g0:gon - g0 + HORIZON, sb].astype(np.float32)
            Vb = real["V"][gon - g0 - 12:gon - g0 + HORIZON, sb].astype(np.float32)
            f = {k: v[sb] for k, v in fd.items()}
            if np.isfinite(Vb).mean() < 0.9 or not all(np.isfinite(v) for v in f.values()) or not f["qc"] > 0:
                stats["data"] += 1
                continue
            Qb = np.where(np.isfinite(Qb), Qb, np.nanmean(Qb))
            m0 = int(rng.integers(0, 5))
            D = int(rng.integers(10, 61))
            loss = float(rng.uniform(0.10, 1.0)) if P["beta"] is None else 0.05 + 0.9 * float(rng.beta(*P["beta"]))
            loss = min(loss, 0.97)                                  # a trickle always passes (speed 0 = no value)
            ramp = int(rng.integers(P["ramp"][0], P["ramp"][1] + 1))
            x0 = float(rng.uniform(0.02, 0.98)) * float(Dm[sb, KC + 1])
            A = np.repeat(Qb / 5.0, 5)
            out, L, Lr, Nq, q_inc, mc = simulate(A, f["qc"] / 5.0, f["vf"], f["kj"], f["wave"], m0, D, loss, ramp)
            site = {"sid": len(sites), "sb": sb, "gon": gon, "m0": m0, "dur": D, "loss": loss, "ramp": ramp, "x0": x0,
                    "max_queue_veh": float(Nq.max()), "max_queue_mi": float(L.max()), "visible": bool(Nq.max() > 0),
                    "cleared": bool(Nq[-1] <= 0), "tod": gon % DAY, "rural": int(s.rural.values[sb]),
                    "usual_flow": float(PQ[gon, sb])}
            if not site["cleared"]:
                continue                                            # queue not gone after 3 hours: not used
            done += 1
            sites.append(site)
            if not site["visible"]:
                continue                                            # demand under the reduced capacity: nothing changes
            used[lo - g0:hi - g0][:, wide] = True
            sid[gon - g0:gon - g0 + HORIZON + 12][:, cc] = site["sid"]
            pqb = float(PQ[gon, sb])
            mins = np.arange(len(A))
            noise = rng.normal(size=(3, HORIZON, 2 * KC + 1))
            for pos in range(2 * KC + 1):
                i = cor[pos]
                if i < 0:
                    continue
                fi = {k: v[i] for k, v in fd.items()}
                if not all(np.isfinite(v) for v in fi.values()):
                    continue
                sl = slice(gon - g0, gon - g0 + HORIZON)
                v0, q0, o0 = (real[k][sl, i].astype(np.float32) for k in ("V", "Q", "O"))
                ok = np.isfinite(v0)
                qm, vm, om = np.repeat(q0 / 5.0, 5), np.repeat(v0, 5), np.repeat(o0, 5)
                if pos <= KC:                                       # upstream of the point (the queue side)
                    d = x0 - float(Dm[sb, pos])
                    scale = float(np.clip(PQ[gon, i] / pqb, 0.5, 2.0)) if np.isfinite(PQ[gon, i]) and pqb > 0 else 1.0
                    inq = (Nq > 0) & (d < L)
                    if not inq.any():
                        continue
                    rec = inq & (mins >= mc) & (d < Lr)
                    jam = inq & ~rec
                    qj = q_inc * scale                              # per minute
                    kq = np.maximum(fi["kj"] - qj * 60.0 / fi["wave"], fi["kc"])
                    vj = np.clip(qj * 60.0 / kq, 3.0, fi["vf"])
                    qr = min(fi["qc"] / 5.0, f["qc"] / 5.0 * scale)
                    kr = max(fi["kj"] - qr * 60.0 / fi["wave"], fi["kc"])
                    vr = float(min(qr * 60.0 / kr, 0.9 * fi["vf"]))
                    qm = np.where(jam, qj, np.where(rec, qr, qm))
                    vm = np.where(jam, vj, np.where(rec, vr, vm))
                    om = np.where(jam, np.minimum(fi["occ"] * kq, 0.9), np.where(rec, min(fi["occ"] * qr * 60.0 / vr, 0.9), om))
                    aff = inq
                else:                                               # downstream: flow cut after the travel time
                    e = float(Dm[sb, pos]) - x0
                    tau = int(round(e / fi["vf"] * 60.0))
                    with np.errstate(invalid="ignore", divide="ignore"):
                        rho = np.where(A > 0, out / A, 1.0)
                    rho = np.r_[np.ones(tau), rho][:len(A)]
                    aff = np.abs(rho - 1.0) > 1e-9
                    if not aff.any():
                        continue
                    qn = np.minimum(qm * rho, fi["qc"] / 5.0 * 1.05)
                    vn = vm + 2.0 * np.clip(1.0 - rho, 0.0, 1.0)
                    with np.errstate(invalid="ignore", divide="ignore"):
                        om = np.where(aff, om * np.where(qm > 0, qn / qm, 1.0) * vm / vn, om)
                    qm, vm = np.where(aff, qn, qm), np.where(aff, vn, vm)
                q5 = qm.reshape(-1, 5).sum(1)
                with np.errstate(invalid="ignore", divide="ignore"):
                    v5 = np.where(q5 > 0, (qm * vm).reshape(-1, 5).sum(1) / q5, vm.reshape(-1, 5).mean(1))
                o5 = om.reshape(-1, 5).mean(1)
                fr = aff.reshape(-1, 5).mean(1)
                z = noise[:, :, pos] * fr
                v5 = v5 * np.exp(P["noise_v"] * z[0])
                q5 = np.maximum(np.round(q5 * np.exp(P["noise_q"] * z[1])), 0.0)
                o5 = np.clip(o5 * np.exp(P["noise_o"] * z[2]), 0.0, 0.95)
                ch = ok & (fr > 0)
                for k, x in (("V", v5), ("Q", q5), ("O", o5)):
                    col = syn[k][sl, i]
                    col[ch] = x[ch].astype(np.float16)
                    syn[k][sl, i] = col
        if day % 5 == 0:
            print("day", day, "sites", len(sites), "visible", sum(x["visible"] for x in sites), round(time.time() - t0), "s", flush=True)
    for k in ("V", "O", "Q"):
        out_ = np.memmap(os.path.join(WORK, f"syn_{k}.f16"), np.float16, "w+", shape=(T, N))
        out_[:] = syn[k]
        out_.flush()
        del out_
    changed = 0
    for a in range(0, T, DAY):
        ch = np.zeros((min(a + DAY, T) - a, N), bool)
        for k in ("V", "O", "Q"):
            x, y = syn[k][a:a + DAY], np.asarray(real[k][a:a + DAY])
            ch |= ~((x == y) | (np.isnan(x) & np.isnan(y)))
        changed += int(ch.sum())
    np.save(os.path.join(WORK, "syn_sid.npy"), sid)
    np.save(os.path.join(WORK, "syn_mask.npy"), sid >= 0)
    df = pd.DataFrame(sites)
    df.to_csv(os.path.join(WORK, "syn_sites.csv"), index=False, lineterminator="\n")
    stats.update(sites=len(df), visible=int(df.visible.sum()), changed_cells=changed, version=version,
                 night_share=float(((df.tod < 72) | (df.tod >= 264)).mean()), rural_share=float(df.rural.mean()))
    write_json(os.path.join(WORK, "syn_gen.json"), stats)
    print(stats)


def score():
    """Cross-fit first stage on the cells of the synthetic windows; the rest is the real train score."""
    import lightgbm as lgb
    import importlib
    import xtc
    s1 = importlib.import_module("02_stage1_scores")
    _, g0, g1 = SPANS["train"]
    T = g1 - g0
    w = SynWorld()
    s = sensors()
    nb = {k: s[k].values for k in ("up1", "dn1", "up2", "dn2")}
    gb = [lgb.Booster(model_file=os.path.join(WORK, f"model_cf{k}.txt")) for k in (0, 1)]
    mask = np.load(os.path.join(WORK, "syn_mask.npy"), mmap_mode="r")
    qm = np.load(os.path.join(WORK, "qmap.npz"))
    out = np.memmap(os.path.join(WORK, "score_syn.f16"), np.float16, "w+", shape=(T, N))
    out[:] = score_mm("train")[:]
    t0 = time.time()
    B = 36
    for a in range(0, T, B):
        b = a + B
        mk = np.asarray(mask[a:b])
        if not mk.any():
            continue
        V, O, Q, PV, PO, PQ = (w.blk(k, g0 + a - xtc.HIST + 1, g0 + b) for k in ("V", "O", "Q", "PV", "PO", "PQ"))
        ti, si = np.nonzero(mk & np.isfinite(V[xtc.HIST - 1:]))
        z = np.asarray(out[a:b], np.float32)
        z[mk] = np.nan
        if len(ti):
            g = np.arange(g0 + a, g0 + b)
            X = xtc.features(V, O, Q, (PV, PO, PQ), nb, s.dist_up.values, s.dist_dn.values, g % DAY,
                             (w.epoch.dayofweek + g // DAY) % 7, (ti, si))
            raw = gb[1 - ((g0 + a) // WEEK) % 2].predict(X, raw_score=True, num_threads=THREADS)
            z[ti, si] = s1.apply_map(raw.astype(np.float32), qm["qa"], qm["qb"])
        out[a:b] = z
        if (a // B) % 40 == 0:
            print("score", a, "of", T, round(time.time() - t0), "s", flush=True)
    out.flush()
    print("done", round(time.time() - t0), "s")


def label():
    """Exact labels: positive = within 3 km (along the road) of the point and at most 30 minutes after onset."""
    _, g0, g1 = SPANS["train"]
    w = World("xt")
    s = sensors()
    C, Dm = corridor(s)
    z = np.load(os.path.join(WORK, "cand_syn.npz"))
    sid = np.load(os.path.join(WORK, "syn_sid.npy"), mmap_mode="r")
    st = pd.read_csv(os.path.join(WORK, "syn_sites.csv"))
    g, sn = z["g"], z["s"]
    k = np.asarray(sid[g - g0, sn]).astype(int)
    sb, gon = st.sb.values[k], st.gon.values[k]
    onset = w.e_min + 5 * gon + st.m0.values[k]
    dt = z["ta"] - onset                                        # minutes from the onset to the step being known
    pm, sgn = s.abs_pm.values, np.where(s["dir"].isin(["N", "E"]).values, 1.0, -1.0)
    along = (pm[sn] - pm[sb]) * sgn[sb] - st.x0.values[k]        # miles downstream of the point (negative = upstream)
    y = (dt >= 0) & (dt <= 30) & (np.abs(along) <= MI3)
    real = np.load(os.path.join(WORK, "cand_train.npz"))
    new = ~np.isin(g.astype(np.int64) * N + sn, real["g"].astype(np.int64) * N + real["s"])
    use = new & (dt >= 0)                                       # rows the injection created, after the onset
    np.savez(os.path.join(WORK, "syn_labels.npz"), sid=k, dt=dt, along=along, y=y & use, new=new, use=use,
             visible=st.visible.values[k], tod=st.tod.values[k], rural=st.rural.values[k], usual_flow=st.usual_flow.values[k])
    per = pd.DataFrame({"sid": k, "y": y}).groupby("sid").y.agg(["size", "sum"])
    y = y & use
    per = pd.DataFrame({"sid": k[use], "y": y[use]}).groupby("sid").y.agg(["size", "sum"])
    info = {"candidate_steps": int(use.sum()), "positive": int(y.sum()), "tail_or_late": int((use & ~y).sum()),
            "not_candidates_in_real": int(new.sum()), "sites": int(len(st)), "sites_visible": int(st.visible.sum()),
            "sites_with_candidate": int(len(per)), "sites_with_positive": int((per["sum"] > 0).sum())}
    write_json(os.path.join(WORK, "syn_label.json"), info)
    print(info)


SHAPE_DROP = ("tod", "dow", "weekend", "district", "rural", "lanes", "pv0", "po0", "pq0", "ff", "pv_ff", "dist_p")


def realism():
    """Can a classifier tell synthetic positive steps from real strict-positive steps? Inputs: the verifier's,
    without clock, place and usual-level inputs (the sampling differs there on purpose). Out of fold by week."""
    import lightgbm as lgb
    from sklearn.metrics import roc_auc_score
    import pv
    real = np.load(os.path.join(WORK, "cand_train.npz"))
    Xr = np.load(os.path.join(WORK, "X_train.npy"), mmap_mode="r")
    Xs = np.load(os.path.join(WORK, "X_syn.npy"), mmap_mode="r")
    zs = np.load(os.path.join(WORK, "cand_syn.npz"))
    lab = np.load(os.path.join(WORK, "syn_labels.npz"))
    ir = np.nonzero(real["lc"])[0]
    isyn = np.nonzero(lab["y"] & (np.abs(lab["along"]) <= 0.6))[0]
    rng = np.random.default_rng(5)
    if len(ir) > 4 * len(isyn):
        ir = np.sort(rng.choice(ir, 4 * len(isyn), replace=False))
    cols = [j for j, n in enumerate(pv.NAMES[:pv.N_SENSOR]) if not n.startswith(SHAPE_DROP)]
    X = np.vstack([np.asarray(Xr[ir])[:, cols], np.asarray(Xs[isyn])[:, cols]])
    y = np.r_[np.zeros(len(ir)), np.ones(len(isyn))]
    fold = np.r_[(real["g"][ir] // WEEK) % 2, (zs["g"][isyn] // WEEK) % 2]
    p = np.zeros(len(y))
    gain = np.zeros(len(cols))
    for f in (0, 1):
        m = fold != f
        bst = lgb.train(dict(objective="binary", learning_rate=0.08, num_leaves=31, min_data_in_leaf=50, verbose=-1,
                             num_threads=THREADS, seed=1), lgb.Dataset(X[m], y[m]), 150)
        p[~m] = bst.predict(X[~m])
        gain += bst.feature_importance("gain")
    auc = float(roc_auc_score(y, p))
    names = [pv.NAMES[j] for j in cols]
    top = [names[j] for j in np.argsort(-gain)[:12]]
    med = {n: [float(np.nanmedian(X[y == 0][:, names.index(n)])), float(np.nanmedian(X[y == 1][:, names.index(n)]))] for n in top}
    ver = __import__("json").load(open(os.path.join(WORK, "syn_gen.json")))["version"]
    info = {"version": ver, "auc": auc, "real_rows": int(len(ir)), "synthetic_rows": int(len(isyn)), "top_inputs": top,
            "median_real_vs_synthetic": med}
    write_json(os.path.join(WORK, f"syn_realism_v{ver}.json"), info)
    print(info)


if __name__ == "__main__":
    k = sys.argv[1]
    if k == "gen":
        gen(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    else:
        {"score": score, "label": label, "realism": realism}[k]()
