"""Description on CHOOSE only (TEST is not read): which inputs the frozen S ranking leans on, and how far single
numbers the product already has would go.

  python 11_describe.py      -> work/describe_choose.json, work/describe_choose.md"""
import importlib

import numpy as np
import pandas as pd

import meas
import tr

t7 = importlib.import_module("07_test")
GROUPS = {"log line (L inputs)": lambda c: not c.startswith(("p_", "s_")) and c != "pm",
          "place, clock, which sensors work (P inputs)": lambda c: c.startswith("p_") or c == "pm",
          "gross delay already measured (s_g*)": lambda c: c.startswith("s_g"),
          "queue reach, slow stations, growth": lambda c: c.startswith(("s_reach", "s_qn")),
          "scene zone (-0.5 to 1 mile)": lambda c: c.startswith("s_sc_"),
          "upstream 1-3 miles": lambda c: c.startswith("s_u1_"),
          "upstream 3-5 and 5-10 miles (demand)": lambda c: c.startswith(("s_u3_", "s_u5_")),
          "downstream and capacity (s_dn_*, s_cap_*, s_thru)": lambda c: c.startswith(("s_dn_", "s_cap", "s_thru"))}
SINGLE = {"gross delay at the newest step (Q)": ("Q1", 1), "slow stations in the queue (fuse: queue length)": ("s_qn", 1),
          "queue reach, miles": ("s_reach", 1), "lowest speed / usual at the scene (fuse: slow, very slow)": ("s_sc_minr", -1),
          "lowest speed at the scene (fuse: blocked)": ("s_sc_minv", -1), "highest occupancy at the scene": ("s_sc_maxocc", 1)}


def top(y, s, f=0.05):
    o = meas.order_of(s)
    return float(y[o[:int(np.floor(f * len(y)))]].sum() / y.sum())


def main():
    T = pd.read_parquet(f"{tr.WORK}/tab_COL_h10.parquet")
    T = T[T.span == "CHOOSE"].reset_index(drop=True)
    y = T.F10.values.astype(np.float64)
    m = t7.load_model("COL", 10, "S", "reg")
    X = T[m["columns"]]
    base = top(y, m["model"].predict(X))
    rng = np.random.default_rng(3)
    out = {"S_top5_on_choose": base, "drop_when_shuffled": {}, "single_numbers_top5": {}}
    for g, f in GROUPS.items():
        cols = [c for c in m["columns"] if f(c)]
        drops = []
        for _ in range(5):
            Xs = X.copy()
            p = rng.permutation(len(X))
            Xs[cols] = X[cols].values[p]
            drops.append(base - top(y, m["model"].predict(Xs)))
        out["drop_when_shuffled"][g] = {"inputs": len(cols), "drop_points": 100 * float(np.mean(drops))}
    for k, (c, sg) in SINGLE.items():
        v = T[c].values.astype(np.float64)
        out["single_numbers_top5"][k] = top(y, np.where(np.isfinite(v), sg * v, -np.inf))
    tr.write_json(f"{tr.WORK}/describe_choose.json", out)
    L = [f"S's top 5% holds {100 * base:.1f}% of the future delay on CHOOSE. Shuffling one group of inputs among the incidents (mean of 5 shuffles) lowers it by:\n",
         "| group of inputs | inputs | points lost |", "|---|---|---|"]
    for g, v in sorted(out["drop_when_shuffled"].items(), key=lambda kv: -kv[1]["drop_points"]):
        L.append(f"| {g} | {v['inputs']} | {v['drop_points']:.1f} |")
    L += ["", "Ranking by one number alone, top 5% on CHOOSE:\n", "| number | share of future delay held |", "|---|---|"]
    for k, v in sorted(out["single_numbers_top5"].items(), key=lambda kv: -kv[1]):
        L.append(f"| {k} | {100 * v:.1f}% |")
    tr.write_text(f"{tr.WORK}/describe_choose.md", "\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
