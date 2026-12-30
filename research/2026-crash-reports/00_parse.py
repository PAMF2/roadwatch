"""Stage 0a. Parse the PeMS clearinghouse daily files (station 5-minute) into compact arrays, one file per
district and day: work/day/dDD_YYYY_MM_DD.npz. Mainline stations only.

  python 00_parse.py            parse every complete file not parsed yet, then stop
  python 00_parse.py --watch    the same, again every 60 s, until all 522 files are parsed (or 8 hours)

Assumed layout (classic PeMS "station 5-minute"), checked against the values of 28 Dec, District 4:
 0 timestamp (start of the interval, local), 1 station, 2 district, 3 freeway, 4 direction, 5 lane type,
 6 station length (miles), 7 samples, 8 % observed, 9 total flow (vehicles per 5 min), 10 average occupancy (0-1),
 11 average speed (mph), then for each of 8 lanes: samples, flow, occupancy, speed, observed (0/1).
Checks that hold: 52 fields; % observed = 100 x mean of the lanes' observed flags; samples = 10 per lane;
total flow = sum of lane flows."""
import glob
import os
import sys
import time

import numpy as np

from c26 import ARCH, DAYDIR, DISTRICTS

SRC = os.path.join(ARCH, "data")


def parse(path):
    import pyarrow.csv as pc
    import pyarrow.compute as cp
    import pyarrow as pa
    name = os.path.basename(path)
    out = os.path.join(DAYDIR, name[:3] + "_" + name[-17:-7] + ".npz")
    types = {f"f{i}": pa.float32() for i in range(6, 52)}
    types.update({"f0": pa.string(), "f1": pa.int64(), "f2": pa.int64(), "f3": pa.int64(), "f4": pa.string(),
                  "f5": pa.string()})
    tb = pc.read_csv(path, read_options=pc.ReadOptions(autogenerate_column_names=True),
                     convert_options=pc.ConvertOptions(column_types=types, strings_can_be_null=True))
    assert tb.num_columns == 52, (name, tb.num_columns)
    tb = tb.filter(cp.equal(tb["f5"], "ML"))
    col = lambda i: tb[f"f{i}"].to_numpy(zero_copy_only=False)
    ts = tb["f0"].to_pandas()
    u, inv = np.unique(ts.values.astype(str), return_inverse=True)
    import pandas as pd
    ut = pd.to_datetime(u, format="%m/%d/%Y %H:%M:%S")
    day = pd.Timestamp(name[-17:-7].replace("_", "-"))
    step_u = ((ut - day) / pd.Timedelta(minutes=5)).astype(int).values
    step = step_u[inv]
    ids, si = np.unique(col(1), return_inverse=True)
    n = len(ids)
    ok = (step >= 0) & (step < 288)
    # first occurrence wins (the repeated hour of 1 Nov): write in reverse order
    order = np.nonzero(ok)[0][::-1]
    st, sj = step[order], si[order]

    def grid(v, fill=np.nan, dtype=np.float16):
        a = np.full((288, n), fill, dtype)
        a[st, sj] = v[order]
        return a

    obs = col(8)
    z = {"ids": ids.astype(np.int64), "speed": grid(col(11)), "flow": grid(col(9)), "occ": grid(col(10)),
         "obs": grid(np.nan_to_num(obs, nan=0), 0, np.uint8), "samples": grid(np.nan_to_num(col(7), nan=0), 0, np.uint16)}
    first = np.zeros(n, np.int64)
    first[si[::-1]] = np.arange(len(si))[::-1]
    z["fwy"] = col(3)[first].astype(np.int64)
    z["dir"] = np.asarray(tb["f4"].to_pandas().values[first], dtype="U1")
    z["length"] = col(6)[first].astype(np.float32)
    z["district"] = np.int64(int(name[1:3]))
    z["rows_ml"] = np.int64(len(step))
    z["dup_rows"] = np.int64(len(step) - len(np.unique(step.astype(np.int64) * n + si)))
    # lanes
    lsp = np.stack([grid(col(12 + 5 * k + 3)) for k in range(8)], -1)      # [288, n, 8] speed
    lfl = np.stack([grid(col(12 + 5 * k + 1)) for k in range(8)], -1)
    loc = np.stack([grid(col(12 + 5 * k + 2)) for k in range(8)], -1)
    lob = np.stack([grid(np.nan_to_num(col(12 + 5 * k + 4), nan=0), 0, np.uint8) for k in range(8)], -1) > 0
    z["lane_speed"], z["lane_flow"], z["lane_occ"] = lsp, lfl, loc
    z["lane_obs"] = np.packbits(lob, axis=-1, bitorder="little")[..., 0]
    # summaries over the observed lanes, where at least 2 lanes are observed
    import warnings
    warnings.simplefilter("ignore", RuntimeWarning)
    m = lob & np.isfinite(lsp)
    two = m.sum(-1) >= 2
    f32 = lambda a: np.where(m, a.astype(np.float32), np.nan)
    v, o, f = f32(lsp), f32(loc), f32(lfl)
    nanto = lambda a: np.where(two, a, np.nan).astype(np.float16)
    z["lvmin"], z["lvmax"] = nanto(np.nanmin(v, -1)), nanto(np.nanmax(v, -1))
    z["lomin"], z["lomax"] = nanto(np.nanmin(o, -1)), nanto(np.nanmax(o, -1))
    mean_f = np.nanmean(f, -1)
    z["lfrel"] = nanto(np.where(mean_f > 0, np.nanmin(f, -1) / np.maximum(mean_f, 1e-6), np.nan))
    np.savez_compressed(out + ".tmp.npz", **z)
    os.replace(out + ".tmp.npz", out)
    return name, n


def todo():
    out = []
    for p in sorted(glob.glob(os.path.join(SRC, "d*_text_station_5min_2026_*.txt.gz"))):
        name = os.path.basename(p)
        if int(name[1:3]) not in DISTRICTS:
            continue
        if not os.path.exists(os.path.join(DAYDIR, name[:3] + "_" + name[-17:-7] + ".npz")):
            out.append(p)
    return out


def main():
    from multiprocessing import Pool
    watch = "--watch" in sys.argv
    t_end = time.time() + 8 * 3600
    with Pool(2, maxtasksperchild=1) as pool:
        while True:
            files = todo()
            if files:
                for name, n in pool.imap_unordered(parse, files):
                    print(time.strftime("%H:%M:%S"), name, n, "mainline stations", flush=True)
            n_done = len(glob.glob(os.path.join(DAYDIR, "d*.npz")))
            if not watch or n_done >= 522 or time.time() > t_end:
                print("parsed files:", n_done, flush=True)
                break
            time.sleep(60)


if __name__ == "__main__":
    main()
