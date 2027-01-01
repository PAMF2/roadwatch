"""Tables of incidents with outcome and inputs (plan sections 2-4), 2024.

  python 04_table.py COL|ALL|COLP

Writes work/out_<SET>.parquet (every incident on a chain with sensors: outcome, has-sensors flag), and for COL / ALL
work/tab_<SET>_h<5|10|20>.parquet (incidents that have the sensors: outcome, inputs L, P, S, persistence rankings),
work/features_<SET>.json (input names per set, encoders, the major cut of each decision time)."""
import sys

import numpy as np
import pandas as pd

import feat
import tr


def load_month(name, mo):
    z = np.load(f"{tr.WORK}/x_{name}_{mo:02d}.npz")
    return z["row"], z["ser"], z["tot"], z["zone"], z["pp"]


def main():
    name = sys.argv[1]
    Ev = pd.read_csv(f"{tr.WORK}/events_{name}.csv", keep_default_na=False)
    Ev["day"] = Ev.tmin.values // 1440
    Ev["mod"] = Ev.tmin.values % 1440
    Ev["dow"] = (Ev.day.values + 6) % 7
    months = list(range(3, 13))
    outs = []
    for mo in months:
        row, ser, tot, zone, pp = load_month(name, mo)
        o = pd.DataFrame(feat.outcome(ser, tot))
        o.insert(0, "row", row)
        o["elig"] = feat.eligible(ser, pp)
        o["n_st"] = pp[:, 0]
        o["d_station"] = pp[:, 14]
        outs.append(o)
    O = pd.concat(outs, ignore_index=True)
    for c in ("id", "tmin", "day", "district", "chain", "x", "route", "dir", "pm", "n_all"):
        O[c] = Ev[c].values[O.row.values]
    O["span"] = tr.span_of(O.day.values)
    O.to_parquet(f"{tr.WORK}/out_{name}.parquet", index=False)
    print(name, "incidents on a chain:", len(O), "with sensors:", int(O.elig.sum()), flush=True)
    fit = (O.span.values == "FIT")
    nch = int(Ev.chain.max()) + 1
    if name == "COLP":                     # placebo moments: cut, encoders and past incidents of the true collisions
        F = tr.read_json(f"{tr.WORK}/features_COL.json")
        cuts, enc = {int(k): v for k, v in F["major_cut_vehicle_hours"].items()}, F["encoders"]
        H = pd.read_parquet(f"{tr.WORK}/hist_inc_COL.parquet")
    else:
        cuts = {h: float(np.percentile(O[f"F{h}"].values[fit & O.elig.values], 95)) for h in tr.HS}
        H = pd.DataFrame({"chain": O.chain.values[fit], "x": O.x.values[fit], "day": O.day.values[fit], "D": O.D.values[fit],
                          "major": (O.F10.values[fit] >= cuts[10]).astype(float), "elig": O.elig.values[fit]})
        H.to_parquet(f"{tr.WORK}/hist_inc_{name}.parquet", index=False)
        enc = feat.encoders(Ev.iloc[O.row.values[fit]])
    PI = feat.past_incidents(H, O.chain.values, O.x.values, np.where(fit, O.day.values, -1), nch, fit)
    names = {}
    for h in ((10,) if name == "COLP" else tr.HS):
        parts = []
        k = 0
        for mo in months:
            row, ser, tot, zone, pp = load_month(name, mo)
            n = len(row)
            el = O.elig.values[k:k + n]
            E = Ev.iloc[row[el]].reset_index(drop=True)
            fl = feat.log_inputs(E, h, enc)
            fp = feat.place_inputs(E, ser[el], zone[el], pp[el], h, PI.iloc[k:k + n][el].reset_index(drop=True))
            fs = feat.sensor_inputs(ser[el], zone[el], h)
            q = pd.DataFrame(feat.persistence(ser[el], h))
            q["qvis"] = ser[el][:, 4, tr.K_of(h) + feat.R0] >= 1
            meta = O.iloc[k:k + n][el].drop(columns=["district", "route", "pm"]).reset_index(drop=True)   # also inputs
            parts.append(pd.concat([meta, fl, fp, fs, q], axis=1))
            names = {"L": list(fl.columns), "P": list(fl.columns) + list(fp.columns),
                     "S": list(fl.columns) + list(fp.columns) + list(fs.columns)}
            k += n
        T = pd.concat(parts, ignore_index=True)
        T["major"] = T[f"F{h}"].values >= cuts[h]
        T.to_parquet(f"{tr.WORK}/tab_{name}_h{h}.parquet", index=False)
        print(name, "h", h, T.shape, flush=True)
    if name == "COLP":
        return
    tr.write_json(f"{tr.WORK}/features_{name}.json", {"inputs": names, "categorical": list(feat.LCAT), "encoders": enc,
                                                      "major_cut_vehicle_hours": cuts})


if __name__ == "__main__":
    main()
