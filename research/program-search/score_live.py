"""The frozen candidate on the live PeMS 5-minute files (district 04).

  python score_live.py            read every live file, score the live steps, append new alarms to alarms.jsonl
  python score_live.py --frozen other.json --out other.jsonl      (for a check with another frozen file)

Live files: ../../local/pems_live/data/D04_YYYYMMDDHHMMSS.gz, first line = start of the
5-minute interval, then one line per station: station, flow, occupancy, speed, ..., % observed in column 10
(the base's reading in its score_live.py; no lane values). Model, state and thresholds: frozen.json (written
after validation). The candidate gets a view of the same kind as in the evaluator: the 14 days before the live
day from the archive (the base's arrays), then the live day. Usual profile of the live day: base plan section 3
(same weekday on the three most recent archive days, slot +-2 steps, measuring values only). Lane inputs are
missing live (NaN). Safe to run again: an alarm (station, time, level) is written once.
Nothing here is evaluated: there are no settled collision labels for these days. An alarm means "unusual
slowdown here", never "collision"."""
import glob
import gzip
import io
import json
import os
import pickle
import sys

import evaluate as E

HERE = os.path.dirname(os.path.abspath(__file__))
LIVE = "../../local/pems_live/data"
arg = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
FROZEN = arg("--frozen", os.path.join(HERE, "frozen.json"))
ALARMS = arg("--out", os.path.join(HERE, "alarms.jsonl"))
LANE = ("lvmin", "lvmax", "lomin", "lomax", "lfrel")
QUIET = 6


class LiveView:
    """Same attributes and get() as evaluate.View; rows = 14 days before the live day, then the live day."""

    def __init__(self, arrays, g0, first, S, own):
        np = E.np
        self._a = arrays
        self.g0, self.first = g0, first
        self.T = len(arrays["speed"])
        self.t1 = g0 + self.T
        self.out0 = max(first - E.LEAD, 0)
        self.n_out = self.T - self.out0
        self.S, self.own = S, own
        self.n, self.n_own = arrays["speed"].shape[1], len(own)
        self.step = np.arange(g0, self.t1)
        self.labelled = False

    def get(self, name, a=0, b=None):
        b = self.T if b is None else min(b, self.T)
        return self._a[name][max(a, 0):b].copy()

    def labels(self, post=30):
        raise PermissionError("a live view has no labels")


def usual_live(day, cols):
    """Usual speed, occupancy, flow, spread [288, n] of a day after the archive (base plan, section 3)."""
    np, c26 = E.np, E.c26
    have = np.load(os.path.join(c26.WORK, "have.npy"))[c26.DISTRICTS.index(E.DISTS[0])]
    cand = [d for d in range(min(day - 7, c26.NDAYS - 1), 0, -1) if (day - d) % 7 == 0 and have[d]][:3]
    out, parts = {}, {k: [] for k in ("speed", "occ", "flow")}
    for d in cand:
        a, b = d * E.DAY - 2, min((d + 1) * E.DAY + 2, c26.NT)
        obs = c26.rd("obs", a, b, np.uint8, E._N)[:, cols] >= E.OBS_MIN
        for k in parts:
            x = np.full(((d + 1) * E.DAY + 2 - a, len(cols)), np.nan, np.float32)
            v = c26.rd(k, a, b, np.float16, E._N)[:, cols].astype(np.float32)
            v[~obs] = np.nan
            x[:b - a] = v
            parts[k] += [x[j:j + E.DAY] for j in range(5)]
    for k in parts:
        st = np.stack(parts[k], 0)
        out[k] = np.nanmedian(st, 0).astype(np.float32)
        if k == "speed":
            q25, q75 = np.nanpercentile(st, [25, 75], axis=0)
            out["spread"] = np.maximum((q75 - q25) / 1.349, 1.0).astype(np.float32)
    return out, cand


def main():
    E._core()
    np, pd, c26 = E.np, E.pd, E.c26
    fz = E.read_json(FROZEN)
    name = fz["frozen"]
    m = fz["models"][name]
    cand_path = os.path.join(HERE, "cands", name + ".py")
    sp = os.path.join(HERE, "runs", "val", name + ".state.pkl")
    assert E.sha256_file(sp) == m["state_sha256"] and E.sha256_file(cand_path) == m["cand_sha256"]
    mod = E.load_candidate(cand_path)
    with open(sp, "rb") as f:
        state = pickle.load(f)
    own_g, ext = E._ext()
    S = E._S
    ids = pd.Index(S.id.values[ext])
    # ---- live files
    rows = {}
    for p in sorted(glob.glob(os.path.join(LIVE, f"D{E.DISTS[0]:02d}_*.gz"))):
        try:
            txt = gzip.open(p, "rt").read()
        except (OSError, EOFError):
            continue
        head, _, body = txt.partition("\n")
        try:
            ts = pd.to_datetime(head.strip(), format="%m/%d/%Y %H:%M:%S")
        except ValueError:
            continue
        g = int((ts - c26.T0) / pd.Timedelta(minutes=5))
        d = pd.read_csv(io.StringIO(body), header=None, usecols=[0, 1, 2, 3, 10], names=["id", "flow", "occ", "speed", "obs"])
        rows[g] = d
    if not rows:
        sys.exit("no live file")
    g_first, g_last = min(rows), max(rows)
    day0 = g_first // E.DAY
    g0 = (day0 - E.HIST_DAYS) * E.DAY
    T = g_last + 1 - g0
    n = len(ext)
    A = {k: np.full((T, n), np.nan, np.float32) for k in E.FIELDS if k != "obs"}
    A["obs"] = np.zeros((T, n), np.uint8)
    # ---- history from the archive (rows that exist there)
    a1 = min(c26.NT, g_last + 1)
    if a1 > g0:
        for k in E.FIELDS:
            A[k][:a1 - g0] = c26.rd(k, g0, a1, np.uint8 if k == "obs" else np.float16, E._N)[:, ext]
    # ---- live days: values and usual profile
    used = {}
    for day in range(max(day0, c26.NDAYS), g_last // E.DAY + 1):
        u, cand = usual_live(day, ext)
        used[str(c26.T0.date() + pd.Timedelta(days=day))] = [str(c26.T0.date() + pd.Timedelta(days=d)) for d in cand]
        lo, hi = max(day * E.DAY, g0), min((day + 1) * E.DAY, g_last + 1)
        for k in ("speed", "occ", "flow", "spread"):
            A["u_" + k][lo - g0:hi - g0] = u[k][lo - day * E.DAY:hi - day * E.DAY]
    for g, d in rows.items():
        j = ids.get_indexer(d.id.values)
        ok = (j >= 0) & d.speed.notna().values & (d.speed.values > 0)
        for k in ("speed", "flow", "occ"):
            A[k][g - g0, j[ok]] = d[k].values[ok]
        A["obs"][g - g0, j[ok]] = np.clip(np.nan_to_num(d.obs.values[ok]), 0, 100).astype(np.uint8)
    loc = np.full(E._N, -1, np.int64)
    loc[ext] = np.arange(n)
    nb = {k: np.where(S[k].values[ext] >= 0, loc[np.maximum(S[k].values[ext], 0)], -1)
          for k in ("dn1", "dn2", "dn3", "up1", "up2", "up3")}
    SL = pd.DataFrame({"lanes": S.lanes.values[ext], "abs_pm": S.abs_pm.values[ext], "length": S.length.values[ext],
                       "good": S.good.values[ext], **nb})
    first = g_first - g0
    view = LiveView(A, g0, first, SL, loc[own_g])
    sc = np.asarray(mod.score(view, state), dtype=np.float32)[-view.n_out:]
    sc[A["obs"][view.out0:][:, view.own] < E.OBS_MIN] = np.nan
    # ---- alarms: first flagged step of a run (a run ends after 30 minutes without a flag), per level
    seen = set()
    if os.path.exists(ALARMS):
        for ln in open(ALARMS, encoding="utf-8"):
            a = json.loads(ln)
            seen.add((a["station"], a["time"], a["level"]))
    lines = []
    for lv, c in m["levels"].items():
        F = c26.flags_from(sc, c["th"], c["k"])
        on = c26.onsets_from(F)                       # rows out0 .. T-1; the rows before the live steps are lead-in
        off = view.out0
        for r, cc in zip(*np.nonzero(on)):
            g = g0 + off + r
            if g not in rows:
                continue
            j = view.own[cc]
            sg = own_g[cc]
            t = c26.T0 + pd.Timedelta(minutes=5 * int(g))
            rec = {"station": int(S.id.values[sg]), "time": t.strftime("%Y-%m-%d %H:%M"),
                   "alarm_time": (t + pd.Timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M"), "level": lv,
                   "meaning": "unusual slowdown", "score": round(float(sc[r, cc]), 4),
                   "threshold": c["th"], "speed_mph": round(float(A["speed"][g - g0, j]), 1),
                   "usual_speed_mph": round(float(A["u_speed"][g - g0, j]), 1),
                   "occupancy": round(float(A["occ"][g - g0, j]), 4), "observed_pct": int(A["obs"][g - g0, j]),
                   "route": int(S.fwy.values[sg]), "direction": str(S["dir"].values[sg]),
                   "abs_pm": float(S.abs_pm.values[sg]), "lat": float(S.lat.values[sg]), "lon": float(S.lon.values[sg]),
                   "model": name}
            if (rec["station"], rec["time"], rec["level"]) not in seen:
                lines.append(rec)
    with open(ALARMS, "a", encoding="utf-8", newline="\n") as f:
        for a in lines:
            f.write(json.dumps(a) + "\n")
    meas = int((A["obs"][first:][:, view.own] >= E.OBS_MIN).sum())
    summary = {"model": name, "live_steps": len(rows), "first": str(c26.T0 + pd.Timedelta(minutes=5 * g_first)),
               "last": str(c26.T0 + pd.Timedelta(minutes=5 * g_last)), "stations": int(view.n_own),
               "measuring_station_steps": meas, "scored_station_steps": int(np.isfinite(sc[first - view.out0:]).sum()),
               "new_alarms": {lv: sum(1 for a in lines if a["level"] == lv) for lv in m["levels"]},
               "usual_profile_days": used, "lane_inputs": "missing in the live file (NaN)"}
    E.write_json(ALARMS.replace(".jsonl", "_summary.json"), summary)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
