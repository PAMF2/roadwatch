"""Fixed evaluator of the detector search (plan.md, section 2). Never edited after the first score.

  python evaluate.py cands/c_003.py                 search split: fit 1-14 Nov, scored 15-21 Nov
  python evaluate.py cands/c_003.py --phase val     fit 1-21 Nov, scored 22-30 Nov, state saved
  python evaluate.py cands/c_003.py --phase dry     saved state on 22-30 Nov at the thresholds of frozen.json
  python evaluate.py cands/c_003.py --phase test    saved state on 1-14 Dec, once, needs frozen.json

A candidate file defines fit(view) -> state (picklable) and score(view, state) -> float array
[view.T or view.n_out rows, view.n_own stations], higher = more alarm, NaN = cannot alarm.
Several candidate files may be given: they are run one after the other in one process (imports are slow here).
  python evaluate.py --build-cache nov            local copy of the district's columns, days 1-30 Nov (once)
Result: runs/<phase>/<name>.json (objective, table, times). Labels and measures: the base's ev26.Ev.

Version 2 (see plan.md, "Change of the evaluator"): reading only. Arrays come from a compact local copy of the
district's columns (cache/), the station table from a snapshot, labels and the Ev object are kept in memory
between candidates of one process. The base's code (c26.py, ev26.py, f26.py) is imported from a pinned copy in
base_snapshot/ because the base edits its files while the search runs. Nothing that enters a number was changed."""
import os
import sys

THREADS = os.environ.get("EVOLVE_THREADS", "1")
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_k] = THREADS
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True

import gc
import hashlib
import importlib.util
import json
import pickle
import subprocess
import time
import traceback
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "../2026-crash-reports"
DISTS = [4]
HIST_DAYS = 14                     # days of history before the scored span in a score view
BLANK = 24                         # last steps of a fit view whose labels are hidden
CUT, AFTER = 200, 36               # leak check: cut 200 steps into the scored span, view ends 36 steps later
SEARCH_FIT, SEARCH_SCORE = (0, 14), (14, 21)
PHASES = {"search": {"fit": SEARCH_FIT, "span": "search", "budget": 720.0},
          "val": {"fit": (0, 21), "span": "val", "budget": 1080.0},
          "dry": {"fit": None, "span": "val", "budget": 1080.0},
          "test": {"fit": None, "span": "test", "budget": 1440.0}}
CACHE = os.path.join(HERE, "cache")
CACHE_DAYS = {"nov": (0, 30), "dec": (16, 44)}     # dec = the sealed days with their 14 days of history
_MEM, _LAB, _EV = {}, {}, {}
FIELDS = ("speed", "flow", "occ", "lvmin", "lvmax", "lomin", "lomax", "lfrel",
          "u_speed", "u_occ", "u_flow", "u_spread", "obs")


def sha256_file(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def write_json(path, obj):
    def conv(o):
        if hasattr(o, "tolist"):
            return o.tolist()
        return float(o)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, indent=1, default=conv))


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _core():
    """Heavy imports, done in the child process only."""
    global np, pd, c26, f26, Ev, op_summary, LEAD, DAY, OBS_MIN, _S, _N
    sys.path.insert(0, HERE)
    sys.path.insert(0, os.path.join(HERE, "base_snapshot"))     # the base's c26.py, ev26.py, f26.py, pinned
    import numpy as np
    import pandas as pd
    import c26
    c26.ROOT, c26.WORK = BASE, BASE + "/work"                   # data are read from the base's folder
    c26.DAYDIR = c26.WORK + "/day"
    c26.SPANS["search"] = SEARCH_SCORE
    import f26
    from ev26 import Ev, op_summary
    from c26 import LEAD, DAY, OBS_MIN
    snap = os.path.join(CACHE, "stations.csv")
    _S = pd.read_csv(snap)                  # snapshot of the base's table: neighbours stay the same in every phase
    _N = len(c26.stations())
    assert len(_S) == _N


def _ext():
    own_g = np.nonzero(_S.district.isin(DISTS).values)[0]
    return own_g, f26.ext_of(own_g, _S)


def _cache(field, which):
    """Local copy [days * 288, n_ext] of the district's columns (float16; uint8 for obs), memory-mapped."""
    key = (field, which)
    if key not in _MEM:
        p = os.path.join(CACHE, f"{field}_{which}.npy")
        if not os.path.exists(p):
            d0, d1 = CACHE_DAYS[which]
            _ready(d0, d1)
            _, ext = _ext()
            x = np.ascontiguousarray(c26.rd(field, d0 * DAY, d1 * DAY, np.uint8 if field == "obs" else np.float16, _N)[:, ext])
            tmp = p + f".{os.getpid()}.tmp.npy"
            np.save(tmp, x)
            os.replace(tmp, p)
        _MEM[key] = np.load(p, mmap_mode="r")
    return _MEM[key]


class View:
    """What a candidate may read. Rows = 5-minute steps g0 .. t1-1 (global step numbers in `step`), columns =
    the district's stations plus their neighbours (local numbering). `first` = local row of the first scored
    step (0 in a fit view); scores are wanted for the rows `out0 ..` (= first - 24) and the columns `own`."""

    def __init__(self, day0, day1, hist_days, labelled, rows=None, scramble_after=None):
        S = _S
        own_g, ext = _ext()
        self._ext, self._own_g = ext, own_g
        self._which = "nov" if day1 <= CACHE_DAYS["nov"][1] else "dec"
        t0 = day0 * DAY
        self.g0 = max(t0 - hist_days * DAY, 0)
        self.first = t0 - self.g0
        self.t1 = day1 * DAY if rows is None else self.g0 + rows
        self.T = self.t1 - self.g0
        self.out0 = max(self.first - LEAD, 0)
        self.n_out = self.T - self.out0
        loc = np.full(_N, -1, np.int64)
        loc[ext] = np.arange(len(ext))
        self.n = len(ext)
        self.own = loc[own_g]
        self.n_own = len(own_g)
        self.step = np.arange(self.g0, self.t1)
        nb = {k: np.where(S[k].values[ext] >= 0, loc[np.maximum(S[k].values[ext], 0)], -1)
              for k in ("dn1", "dn2", "dn3", "up1", "up2", "up3")}
        self.S = pd.DataFrame({"lanes": S.lanes.values[ext], "abs_pm": S.abs_pm.values[ext],
                               "length": S.length.values[ext], "good": S.good.values[ext], **nb})
        self.labelled = labelled
        self._scr = scramble_after
        self._r0 = self.g0 - CACHE_DAYS[self._which][0] * DAY
        assert self._r0 >= 0

    def get(self, name, a=0, b=None):
        """Array [rows a..b-1, n] of a field: float32 (uint8 for 'obs'). Values as in the archive: where
        obs < 50 the value is imputed by PeMS."""
        if name not in FIELDS:
            raise KeyError(name)
        b = self.T if b is None else min(b, self.T)
        a = max(a, 0)
        M = _cache(name, self._which)
        if self._scr is None:
            x = np.array(M[self._r0 + a:self._r0 + b])
        else:
            x = np.array(M[self._r0:self._r0 + self.T])
            c = self._scr
            rng = np.random.default_rng(zlib.crc32(name.encode()))
            idx = np.arange(self.T)
            idx[c + 1:] = rng.integers(0, c + 1, self.T - c - 1)
            x = x[idx][a:b]
        return x if name == "obs" else x.astype(np.float32)

    def _need(self):
        if not self.labelled:
            raise PermissionError("a score view has no labels")

    def labels(self, post=30):
        """uint8 [T, n]: 0 negative, 1 positive (near station, alarm time in -5..+post min of a crash), 2 unclear.
        The base's f26.labels; the last 2 hours are set to unclear."""
        self._need()
        key = ("labels", self.g0, self.t1, post)
        if key not in _LAB:
            cols = np.zeros(_N, bool)
            cols[self._own_g] = True
            Y = f26.labels(self.g0, self.t1, cols, post)[:, self._ext]
            Y[self.T - BLANK:] = 2
            _LAB[key] = Y
        return _LAB[key].copy()

    def buffer(self):
        """bool [T, n]: some crash (any road) within 3 km and 90 min. Last 2 hours True."""
        self._need()
        key = ("buffer", self.g0, self.t1)
        if key not in _LAB:
            Bf = np.memmap(os.path.join(c26.WORK, "buffer.dat"), dtype=bool, mode="r", shape=(c26.NT, _N))
            c0, c1 = int(self._ext[0]), int(self._ext[-1]) + 1
            x = np.asarray(Bf[self.g0:self.t1, c0:c1])[:, self._ext - c0]
            x[self.T - BLANK:] = True
            _LAB[key] = x
        return _LAB[key].copy()

    def pairs(self):
        """Crash-station pairs of the fit days: DataFrame ci (crash), si (local column), tmin (minutes after the
        global step 0), dist (m). Crashes of the last 2 hours are left out."""
        self._need()
        C = pd.read_csv(os.path.join(c26.WORK, "crashes.csv"), keep_default_na=False)
        z = np.load(os.path.join(c26.WORK, "pairs.npz"))
        loc = np.full(_N, -1, np.int64)
        loc[self._ext] = np.arange(self.n)
        tc = C.tmin.values[z["ci"]].astype(np.float64)
        si = loc[z["si"]]
        own = np.zeros(_N, bool)
        own[self._own_g] = True
        keep = (si >= 0) & own[z["si"]] & (tc >= self.g0 * 5) & (tc < (self.t1 - BLANK) * 5)
        return pd.DataFrame({"ci": z["ci"][keep], "si": si[keep], "tmin": tc[keep], "dist": z["dist"][keep]})


def load_candidate(path):
    name = os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location("cand_" + name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _tail(out, view):
    out = np.asarray(out, dtype=np.float32)
    if out.ndim != 2 or out.shape[1] != view.n_own or out.shape[0] not in (view.T, view.n_out):
        raise ValueError(f"score shape {out.shape}, wanted ({view.T} or {view.n_out}, {view.n_own})")
    return out[-view.n_out:]


def _ready(day0, day1):
    have = np.load(os.path.join(c26.WORK, "have.npy"))
    prof = np.load(os.path.join(c26.WORK, "profile_done.npy"))
    for d in DISTS:
        i = c26.DISTRICTS.index(d)
        if not (have[i, day0:day1].all() and prof[i, day0:day1].all()):
            raise RuntimeError(f"district {d}: days {day0}..{day1 - 1} are not all filled with profiles")


def _measures(span, out, view, frozen_levels, tag):
    """Curve, thresholds and table with the base's Ev. out: [LEAD + nT, n_own]."""
    if span not in _EV:
        ev = Ev(span, DISTS)             # the base's Ev holds the district's columns only
        assert np.array_equal(ev.cidx, view._own_g)
        blank = c26.rd("obs", ev.i0 - LEAD, ev.i1, np.uint8, _N)[:, ev.cidx] < OBS_MIN
        _EV[span] = (ev, blank)
    ev, blank = _EV[span]
    fin = np.isfinite(out)
    Sc = out.copy()
    if fin.any():
        Sc = np.nan_to_num(Sc, nan=np.nan, posinf=float(out[fin].max()), neginf=float(out[fin].min()))
    Sc[blank] = np.nan
    cv = ev.curve(Sc)
    cv.to_csv(tag + "_curve.csv", index=False, lineterminator="\n")
    if frozen_levels is None:
        levels = Ev.choose(cv)
    else:
        levels = frozen_levels
    table, keep = {}, {"cids": ev.cids}
    for lv in ("day", "week", "month"):
        c = levels.get(lv)
        if c is None:
            table[lv] = None
            continue
        k = c["k"]
        r = ev.evaluate(Sc, c["th"], k, detail=True)
        o = op_summary(ev, r)
        table[lv] = {"th": c["th"], "k": k, "share": o["share"], "ci": list(o["ci"]), "ci_day": list(o["ci_day"]),
                     "ci_station": list(o["ci_station"]), "detected": o["detected"], "n": o["n"],
                     "fa_rate": o["fa_rate"], "fa_ci": list(o["fa_ci"]), "target": c26.TARGETS[lv],
                     "alarms": o["alarms"], "false": o["false"], "detecting_alarms": o["detecting_alarms"],
                     "base_weeks": o["base_weeks"], "n_with_other_week": o["n_with_other_week"],
                     "share_on_those": o["share_on_those"], "diff_weeks": o["diff_weeks"],
                     "diff_weeks_ci": list(o["diff_weeks_ci"]), "base_uniform": o["base_uniform"],
                     "median_delay": o["median_delay"], "strict_fa_rate": o["strict_fa_rate"]}
        keep["det_" + lv] = r["det"]
        keep["delay_" + lv] = r["delay"]
        keep["base_weeks_" + lv] = r["base_weeks"]
    np.savez(tag + "_det.npz", **keep)
    shares = [table[lv]["share"] if table[lv] else 0.0 for lv in ("day", "week", "month")]
    return float(np.mean(shares)), table, levels, ev.nC


def run_child(path, phase):
    name = os.path.splitext(os.path.basename(path))[0]
    P = PHASES[phase]
    tag = os.path.join(HERE, "runs", phase, name)
    res = {"candidate": name, "phase": phase, "objective": 0.0, "status": "error", "districts": DISTS,
           "cand_sha256": sha256_file(path), "evaluate_sha256": sha256_file(os.path.abspath(__file__)),
           "threads": THREADS, "budget_s": P["budget"],
           "started_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())}
    try:
        d0, d1 = c26.SPANS[P["span"]]
        frozen_levels = None
        if P["fit"] is None:
            fz = read_json(os.path.join(HERE, "frozen.json"))["models"][name]
            sp = os.path.join(HERE, "runs", "val", name + ".state.pkl")
            if sha256_file(sp) != fz["state_sha256"] or res["cand_sha256"] != fz["cand_sha256"]:
                raise RuntimeError("state or candidate file differs from frozen.json")
            frozen_levels = fz["levels"]
            if phase == "test":
                mark = tag + ".opened"
                if os.path.exists(mark):
                    raise RuntimeError("the sealed days were already scored for this model")
                _ready(d0 - HIST_DAYS, d1)
                with open(mark, "w", encoding="utf-8", newline="\n") as f:
                    f.write(res["started_utc"] + "\n")
        _ready(max(d0 - HIST_DAYS, 0), d1)
        mod = load_candidate(path)
        t_fit = c_fit = 0.0
        if P["fit"] is not None:
            fv = View(P["fit"][0], P["fit"][1], 0, True)
            t, c = time.time(), time.process_time()
            state = mod.fit(fv)
            t_fit, c_fit = time.time() - t, time.process_time() - c
            del fv
            if phase == "val":
                with open(tag + ".state.pkl", "wb") as f:
                    pickle.dump(state, f, protocol=4)
                res["state_sha256"] = sha256_file(tag + ".state.pkl")
        else:
            with open(sp, "rb") as f:
                state = pickle.load(f)
        sv = View(d0, d1, HIST_DAYS, False)
        t, c = time.time(), time.process_time()
        out = _tail(mod.score(sv, state), sv)
        t_score, c_score = time.time() - t, time.process_time() - c
        # the budget is counted in processor seconds of this process (all its threads): the machine is shared
        # and saturated, so wall time would measure the other users; wall time is recorded beside it
        res.update({"fit_s": round(c_fit, 1), "score_s": round(c_score, 1), "time_s": round(c_fit + c_score, 1),
                    "wall_s": round(t_fit + t_score, 1)})
        # leak check: same history, rows after the cut replaced by random earlier rows
        cut = sv.first + CUT
        cvw = View(d0, d1, HIST_DAYS, False, rows=cut + 1 + AFTER, scramble_after=cut)
        t = time.time()
        out2 = _tail(mod.score(cvw, state), cvw)
        m = cut - sv.out0 + 1
        a, b = out[:m], out2[:m]
        with np.errstate(invalid="ignore"):
            same = (a == b) | (np.isnan(a) & np.isnan(b)) | (np.abs(a - b) <= 1e-5 + 1e-3 * np.abs(b))
        res["leak_check"] = {"compared": int(same.size), "different": int((~same).sum()),
                             "seconds": round(time.time() - t, 1)}
        leak = bool((~same).any())
        del out2, cvw
        if phase in ("val", "test"):
            np.save(tag + "_scores.npy", out)
        obj, table, levels, nC = _measures(P["span"], out, sv, frozen_levels, tag)
        res.update({"table": table, "levels": levels, "n_collisions": nC, "objective_unchecked": obj})
        if leak:
            res["status"] = "leak"
        elif c_fit + c_score > P["budget"]:
            res["status"] = "over_budget"
        else:
            res["status"] = "ok"
            res["objective"] = obj
    except Exception:
        res["error"] = traceback.format_exc()[-3000:]
        print(res["error"], flush=True)
    res["ended_utc"] = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())
    write_json(tag + ".json", res)
    print(name, res["status"], res["objective"], flush=True)
    gc.collect()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--build-cache" in sys.argv:
        _core()
        for f in FIELDS:
            _cache(f, args[0])
            print("cache", f, args[0], flush=True)
        return
    phase = "search"
    if "--phase" in sys.argv:
        phase = sys.argv[sys.argv.index("--phase") + 1]
        args.remove(phase)
    paths = [os.path.abspath(a) for a in args]
    if "--child" in sys.argv:
        _core()
        for p in paths:
            run_child(p, phase)
        return
    name_of = lambda p: os.path.splitext(os.path.basename(p))[0]
    tag_of = lambda p: os.path.join(HERE, "runs", phase, name_of(p))
    os.makedirs(os.path.join(HERE, "runs", phase), exist_ok=True)
    if phase == "test":
        for p in list(paths):
            if os.path.exists(tag_of(p) + ".opened"):
                print("refused: the sealed days were already scored for", name_of(p))
                paths.remove(p)
    for p in paths:
        if os.path.exists(tag_of(p) + ".json"):
            os.remove(tag_of(p) + ".json")
    t0 = time.time()
    todo = list(paths)
    while todo:
        hard = (PHASES[phase]["budget"] * 4 + 1800) * len(todo)
        status = "crashed"
        with open(tag_of(todo[0]) + ".log", "a", encoding="utf-8", newline="\n") as log:
            try:
                subprocess.run([sys.executable, os.path.abspath(__file__), *todo, "--phase", phase, "--child"],
                               stdout=log, stderr=subprocess.STDOUT, timeout=hard, cwd=HERE)
            except subprocess.TimeoutExpired:
                status = "killed_over_budget"
        left = [p for p in todo if not os.path.exists(tag_of(p) + ".json")]
        if left:                       # the first one without a result is the one that died
            write_json(tag_of(left[0]) + ".json",
                       {"candidate": name_of(left[0]), "phase": phase, "objective": 0.0, "status": status,
                        "cand_sha256": sha256_file(left[0]),
                        "evaluate_sha256": sha256_file(os.path.abspath(__file__))})
        todo = left[1:]
    for p in paths:
        r = read_json(tag_of(p) + ".json")
        tb = r.get("table") or {}
        cells = " ".join(f"{lv}={100 * tb[lv]['share']:.1f}%@{tb[lv]['fa_rate']:.3f}"
                         for lv in ("day", "week", "month") if tb.get(lv))
        print(f"{name_of(p)} {phase} status={r['status']} objective={100 * r['objective']:.2f} {cells} "
              f"cpu={r.get('time_s')}s wall={r.get('wall_s')}s", flush=True)
    print("all done in", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()
