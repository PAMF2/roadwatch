"""Build the new input groups (arx.py) for the base's train rows and validation rows of one district.
Reads November rows only (steps 0 .. 30*288-1). Writes feat_train_dDD.npy, feat_val_dDD.npy, feat_names.json,
feat_time_dDD.json (process seconds per group).      python 10_feats.py 4"""
import os, sys, time, json
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ[k] = "1"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, "../2026-crash-reports")
import numpy as np
import c26
from c26 import WORK, DAY, OBS_MIN, stations, rd
from f26 import ext_of
import arx
from lean import cols_nov, retry

NOV = 30 * DAY                      # never read a December row
TRAIN_DAYS = 21
dist = int(sys.argv[1])
S = stations()
N = len(S)
tr = np.load(os.path.join(WORK, f"train_d{dist:02d}.npz"))
tr_ti, tr_si = tr["ti"], tr["si"]
va = np.load(os.path.join(WORK, f"valrows_d{dist:02d}.npz"))
va_ti, va_si = va["ti"], va["si"]
assert tr_ti.max() < NOV and va_ti.max() < NOV
own_all = np.unique(np.concatenate([tr_si, va_si]))
ext_all = ext_of(own_all, S)
print("district", dist, "stations with rows", len(own_all), "with neighbours", len(ext_all), flush=True)


def load(name, dtype=np.float16):
    return cols_nov(name, ext_all, dtype, N)


obs = load("obs", np.uint8) >= OBS_MIN
raw = {}
for k in ("speed", "occ", "flow"):
    x = load(k)                         # kept as float16 (memory); cast per chunk
    x[~obs] = np.nan
    raw[k] = x
raw["us"], raw["usp"] = load("u_speed"), load("u_spread")
del obs
pos_all = np.full(N, -1, np.int64)
pos_all[ext_all] = np.arange(len(ext_all))


def ref_days(d):
    return arx.ref_days_train(d, TRAIN_DAYS) if d < TRAIN_DAYS else arx.ref_days_val(d)


FOLDS = [((0, 11), (11, 21)), ((11, 21), (0, 11)), ((0, 21), (21, 30))]     # (fit days, applied days)
out_tr, out_va, names = None, None, None
CPU = {}
steps = 0
CH = 60
def do_chunk(c0):
    global out_tr, out_va, names, steps
    cpu = {}
    own = own_all[c0:c0 + CH]
    e = ext_of(own, S)
    loc = np.full(N, -1, np.int64)
    loc[e] = np.arange(len(e))
    pe = pos_all[e]
    sp, oc, fl, us, usp = (np.ascontiguousarray(raw[k][:, pe], dtype=np.float32) for k in ("speed", "occ", "flow", "us", "usp"))
    z = (sp - us) / usp
    del us, usp
    nb = {k: np.where(S[k].values[e] >= 0, loc[np.maximum(S[k].values[e], 0)], -1) for k in ("dn1", "up1", "dn2", "up2")}
    pm = S.abs_pm.values[e].astype(np.float32)
    T0 = TRAIN_DAYS * DAY
    t = time.process_time()
    const = arx.station_constants(sp[:T0], oc[:T0], fl[:T0])
    cpu["const"] = cpu.get("const", 0) + time.process_time() - t
    isown = np.zeros(N, bool); isown[own] = True
    mt, mv = np.nonzero(isown[tr_si])[0], np.nonzero(isown[va_si])[0]
    blk_t, blk_v, nm_chunk = [], [], []

    def take(F):
        """Gather the rows of this chunk from the grids of one group, then drop the grids (memory)."""
        for k in list(F):
            with np.errstate(over="ignore", invalid="ignore"):
                a = np.clip(F.pop(k), -6e4, 6e4)
            a[~np.isfinite(a)] = np.nan
            blk_t.append(a[tr_ti[mt], loc[tr_si[mt]]].astype(np.float32))
            blk_v.append(a[va_ti[mv], loc[va_si[mv]]].astype(np.float16))
            nm_chunk.append(k)

    t = time.process_time()
    take(arx.group_Q(sp, oc, fl, const, nb["dn1"], nb["up1"]))
    cpu["Q"] = cpu.get("Q", 0) + time.process_time() - t
    t = time.process_time()
    take(arx.group_H(sp, oc, z, const))
    cpu["H"] = cpu.get("H", 0) + time.process_time() - t
    t = time.process_time()
    fs, slow, head = arx.group_S(sp, fl, const, nb["dn1"], nb["up1"], nb["dn2"], nb["up2"], pm)
    take(fs)
    cpu["S"] = cpu.get("S", 0) + time.process_time() - t
    t = time.process_time()
    take(arx.group_R_recur(slow, head, 0, ref_days))
    for nm, x in (("v", sp), ("f", fl)):
        res = np.full(x.shape, np.nan, np.float32); zz = res.copy(); lev = res.copy()
        for (a, b), (p, q) in FOLDS:
            model = arx.lowrank_fit(x[a * DAY:b * DAY].reshape(b - a, DAY, -1))
            res[p * DAY:q * DAY], zz[p * DAY:q * DAY], lev[p * DAY:q * DAY] = arx.lowrank_online(x[p * DAY:q * DAY], model, p * DAY)
        take({f"R_lr{nm}_res": res, f"R_lr{nm}_z": zz, f"R_lr{nm}_lev": lev, f"R_lr{nm}_z_d2": zz - arx._lag(zz, 2)})
    cpu["R"] = cpu.get("R", 0) + time.process_time() - t
    steps += sp.shape[0] * sp.shape[1]
    if names is None:
        names = nm_chunk
        out_tr = np.full((len(tr_ti), len(names)), np.nan, np.float32)
        out_va = np.lib.format.open_memmap(os.path.join(HERE, f"feat_val_d{dist:02d}.npy"), mode="w+", dtype=np.float16,
                                           shape=(len(va_ti), len(names)))
    assert names == nm_chunk
    out_tr[mt] = np.stack(blk_t, 1)
    out_va[mv] = np.stack(blk_v, 1)
    for k, v in cpu.items():
        CPU[k] = CPU.get(k, 0) + v
    print("chunk", c0, len(e), {k: round(v, 1) for k, v in CPU.items()}, flush=True)

for c0 in range(0, len(own_all), CH):
    retry(lambda: do_chunk(c0))
cpu = CPU
np.save(os.path.join(HERE, f"feat_train_d{dist:02d}.npy"), out_tr)
out_va.flush()
with open(os.path.join(HERE, "feat_names.json"), "w", encoding="utf-8", newline="\n") as f:
    json.dump(names, f)
with open(os.path.join(HERE, f"feat_time_d{dist:02d}.json"), "w", encoding="utf-8", newline="\n") as f:
    json.dump({"cpu_seconds": cpu, "station_steps": steps,
               "microseconds_per_station_step": {k: 1e6 * v / steps for k, v in cpu.items()}}, f, indent=1)
print("done", dist, len(names), "inputs; share finite train", np.isfinite(out_tr).mean(0).round(2).tolist(), flush=True)
