"""High-precision ("confirmed") level of round two: confirmed alarms, events, precision (plan.md, section
"Round two, high-precision level"). The same functions serve validation, the unseen test and the live scorer."""
import itertools
import os

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from scipy.stats import beta

from c26 import WORK, DAY, LEAD, QUIET, OBS_MIN, T0, stations, rd, xyz, flags_from
from ev26 import Ev, onsets_nb

LINK_MI, LINK_STEPS = 2.0, 3
RULES = {"n": (None, "month", "week"), "v": (None, 0.8, 0.6), "d": (None, 10.0, 20.0), "s": (None, 0.05, 0.10)}
TARGETS_P = (0.9, 0.8, 0.7, 0.5)
MIN_EVENTS = 15


def passes(f, rule, th_levels):
    """f: dict of per-alarm arrays; rule: dict n/v/d/s -> setting. Missing values fail a rule that needs them."""
    ok = np.ones(len(f["score"]), bool)
    with np.errstate(invalid="ignore"):
        if rule.get("n"):
            ok &= f["nb_score"] >= th_levels[rule["n"]]
        if rule.get("v"):
            ok &= f["ratio"] <= rule["v"]
        if rule.get("d"):
            ok &= f["drop"] >= rule["d"]
        if rule.get("s"):
            ok &= (f["occ_dn"] >= rule["s"]) | (f["occ_up"] >= rule["s"])
    return ok


def features(Sc, V, U, O, t, s, up1, dn1):
    """Confirmation inputs of alarms at rows t (of the block) and columns s. Sc, V, U, O: [T, n] of the same block
    (V, O already NaN where not measuring). up1, dn1: column index of the neighbours (-1 = none)."""
    def g(A, tt, ss):
        bad = (ss < 0) | (tt < 0)
        x = A[np.where(bad, 0, tt), np.where(bad, 0, ss)].astype(np.float32)
        x[bad] = np.nan
        return x
    with np.errstate(invalid="ignore"):
        nb = np.full(len(t), -np.inf, np.float32)
        for j in (up1[s], dn1[s]):
            for l in range(3):
                nb = np.fmax(nb, g(Sc, t - l, j))
        nb[~np.isfinite(nb)] = np.nan
        v0 = g(V, t, s)
        before = np.fmax(np.fmax(g(V, t - 1, s), g(V, t - 2, s)), g(V, t - 3, s))
        o0 = g(O, t, s)
        return {"score": g(Sc, t, s), "nb_score": nb, "ratio": v0 / g(U, t, s), "drop": before - v0,
                "occ_dn": o0 - g(O, t, dn1[s]), "occ_up": g(O, t, up1[s]) - o0}


def merge(g_step, fwy, dirc, pm):
    """Event id of each alarm: same route and direction, <= LINK_MI apart, <= LINK_STEPS steps apart (chains)."""
    n = len(g_step)
    parent = np.arange(n)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    key = fwy.astype(np.int64) * 8 + dirc
    order = np.lexsort((g_step, key))
    ks, ts, ps = key[order], g_step[order], pm[order]
    a = 0
    for b in range(1, n + 1):
        if b == n or ks[b] != ks[a]:
            for i in range(a, b):
                for j in range(i + 1, b):
                    if ts[j] - ts[i] > LINK_STEPS:
                        break
                    if abs(ps[j] - ps[i]) <= LINK_MI:
                        ri, rj = find(order[i]), find(order[j])
                        if ri != rj:
                            parent[rj] = ri
            a = b
    return np.array([find(i) for i in range(n)])


class HP:
    def __init__(self, span, dists, skip_days=()):
        self.ev = ev = Ev(span, dists, skip_days)
        self.skip = set(skip_days)
        S = self.S = ev.S
        c = ev.cidx
        self.g0 = ev.i0 - LEAD
        loc = np.full(len(S), -1, np.int64)
        loc[c] = np.arange(len(c))
        self.up1 = np.where(S.up1.values[c] >= 0, loc[np.maximum(S.up1.values[c], 0)], -1)
        self.dn1 = np.where(S.dn1.values[c] >= 0, loc[np.maximum(S.dn1.values[c], 0)], -1)
        m = rd("obs", self.g0, ev.i1, np.uint8)[:, c] >= OBS_MIN
        self.V = np.where(m, rd("speed", self.g0, ev.i1)[:, c].astype(np.float32), np.nan)
        self.O = np.where(m, rd("occ", self.g0, ev.i1)[:, c].astype(np.float32), np.nan)
        self.U = rd("u_speed", self.g0, ev.i1)[:, c].astype(np.float32)
        self.fwy, self.pm = S.fwy.values[c], S.abs_pm.values[c]
        self.dirc = pd.Categorical(S["dir"].values[c], categories=["N", "S", "E", "W"]).codes
        # truth tables
        C = pd.read_csv(os.path.join(WORK, "crashes.csv"), keep_default_na=False)
        z = np.load(os.path.join(WORK, "pairs.npz"))
        self.near = {}
        for ci, si in zip(z["ci"], z["si"]):
            if loc[si] >= 0:
                self.near.setdefault(int(loc[si]), []).append(float(C.tmin.values[ci]))
        self.near = {k: np.array(v) for k, v in self.near.items()}
        self.ctree = cKDTree(xyz(C.lat.values, C.lon.values))
        self.ctime = C.tmin.values.astype(np.float64)
        self.sxyz = xyz(S.lat.values[c], S.lon.values[c])
        self._wide = {}

    def alarms(self, Sc, th, k):
        """Starts of runs (rows of the span, columns) at this threshold, skipped days left out, with their inputs."""
        on = onsets_nb(flags_from(Sc, th, k), QUIET)[LEAD:]
        t, s = np.nonzero(on)
        keep = ~np.isin((t + self.ev.i0) // DAY, list(self.skip))
        t, s = t[keep], s[keep]
        f = features(Sc, self.V, self.U, self.O, t + LEAD, s, self.up1, self.dn1)
        a_min = 5.0 * (t + self.ev.i0 + 1)
        f["strict"] = np.array([bool(s_ in self.near and np.any((a - self.near[s_] >= -5) & (a - self.near[s_] <= 30)))
                                for s_, a in zip(s, a_min)], bool)
        wide = np.zeros(len(t), bool)
        for i, (s_, a) in enumerate(zip(s, a_min)):
            if s_ not in self._wide:
                self._wide[s_] = self.ctime[self.ctree.query_ball_point(self.sxyz[s_], 3000.0)]
            tc = self._wide[s_]
            wide[i] = bool(np.any((a - tc >= -30) & (a - tc <= 60)))
        f["wide"] = wide
        f["t"], f["s"], f["a_min"] = t, s, a_min
        return f

    def measure(self, f, ok, recall=False):
        """Events and precision of the alarms f[ok]."""
        t, s = f["t"][ok], f["s"][ok]
        if len(t) == 0:
            return {"alarms": 0, "events": 0, "true": 0, "true_wide": 0, "precision": np.nan, "precision_wide": np.nan}
        e = merge(t, self.fwy[s], self.dirc[s], self.pm[s])
        u, inv = np.unique(e, return_inverse=True)
        tr = np.zeros(len(u), bool)
        np.logical_or.at(tr, inv, f["strict"][ok])
        tw = np.zeros(len(u), bool)
        np.logical_or.at(tw, inv, f["wide"][ok])
        first = np.full(len(u), 10 ** 9)
        np.minimum.at(first, inv, t)
        out = {"alarms": int(len(t)), "events": int(len(u)), "true": int(tr.sum()), "true_wide": int(tw.sum()),
               "precision": float(tr.mean()), "precision_wide": float(tw.mean())}
        if recall:
            ev = self.ev
            M = np.zeros((ev.nT, len(ev.cidx)), bool)
            M[t, s] = True
            hit, firsts, _ = ev._hit(M)
            det = ev._per_collision(hit)
            d_pair = np.where(hit, (firsts + 1) * 5.0 - ev.tc[ev.pc], np.inf)
            mn = np.full(ev.nC, np.inf)
            np.minimum.at(mn, ev.pc, d_pair)
            days = (first + ev.i0) // DAY
            n_days = ev.days - len(self.skip)
            rng = np.random.default_rng(99)
            dl = np.array(sorted(set(range(ev.i0 // DAY, ev.i1 // DAY)) - self.skip))
            cnt_e = np.array([(days == d).sum() for d in dl], float)
            ci = {}
            for nm, arr in (("precision", tr), ("precision_wide", tw)):
                cnt_t = np.array([arr[days == d].sum() for d in dl], float)
                idx = rng.integers(0, len(dl), (2000, len(dl)))
                b = cnt_t[idx].sum(1) / np.maximum(cnt_e[idx].sum(1), 1)
                lo, hi = np.percentile(b, [2.5, 97.5])
                k_, n_ = int(arr.sum()), len(arr)
                cl = beta.ppf(0.025, k_, n_ - k_ + 1) if k_ > 0 else 0.0
                ch = beta.ppf(0.975, k_ + 1, n_ - k_) if k_ < n_ else 1.0
                ci[nm] = [float(min(lo, cl)), float(max(hi, ch))]
            sm, _, _, sw = ev.boot(det.astype(float))
            out.update({"precision_ci": ci["precision"], "precision_wide_ci": ci["precision_wide"],
                        "events_per_day": len(u) / n_days, "collisions_found": int(det.sum()),
                        "collisions_in_range": ev.nC, "share_found": sm, "share_found_ci": sw,
                        "median_delay": float(np.median(mn[det])) if det.any() else np.nan})
        return out

    def search(self, Sc, th_levels):
        """Validation search (plan): for each target precision the setting with the most true events."""
        x = Sc[LEAD:][np.isfinite(Sc[LEAD:])]
        top = x[x >= th_levels["month"]]
        grid = np.unique(np.quantile(top, np.r_[0.0, 1 - np.logspace(0, -2.7, 34)[1:]]))
        combos = [dict(zip(RULES, c)) for c in itertools.product(*RULES.values())]
        rows = []
        for k in (1, 2):
            for th in grid:
                f = self.alarms(Sc, th, k)
                if len(f["t"]) == 0:
                    continue
                for rule in combos:
                    m = self.measure(f, passes(f, rule, th_levels))
                    rows.append({"th": float(th), "k": k, **{"rule_" + a: b for a, b in rule.items()}, **m,
                                 "n_rules": sum(v is not None for v in rule.values())})
        R = pd.DataFrame(rows)
        chosen = {}
        for P in TARGETS_P:
            out = {}
            for tag, sub in (("with_rules", R), ("score_only", R[R.n_rules == 0])):
                ok = sub[(sub.precision >= P) & (sub.events >= MIN_EVENTS)]
                if len(ok):
                    b = ok.sort_values(["true", "precision", "n_rules"], ascending=[False, False, True]).iloc[0]
                    out[tag] = {"th": float(b.th), "k": int(b.k),
                                "rule": {a: (None if pd.isna(b["rule_" + a]) else b["rule_" + a]) for a in RULES},
                                "val_events": int(b.events), "val_true": int(b["true"]),
                                "val_precision": float(b.precision), "val_precision_wide": float(b.precision_wide)}
                else:
                    out[tag] = None
            chosen[f"p{int(P * 100)}"] = out
        return R, chosen

    def apply(self, Sc, setting, th_levels, recall=True):
        f = self.alarms(Sc, setting["th"], setting["k"])
        return self.measure(f, passes(f, setting["rule"], th_levels), recall=recall)

    def pr_curve(self, Sc, th_levels, n=40):
        """Precision against share of collisions found over score thresholds (k = 1, no rule)."""
        x = Sc[LEAD:][np.isfinite(Sc[LEAD:])]
        lo = th_levels["week"]
        grid = np.unique(np.quantile(x[x >= lo], np.r_[0.0, 1 - np.logspace(0, -3.0, n)[1:]]))
        out = []
        for th in grid:
            f = self.alarms(Sc, th, 1)
            m = self.measure(f, np.ones(len(f["t"]), bool), recall=True)
            out.append({"th": float(th), **{k: m.get(k) for k in ("events", "true", "precision", "precision_wide",
                                                                "share_found", "events_per_day")}})
        return out
