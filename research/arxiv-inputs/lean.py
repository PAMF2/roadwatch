"""Low-memory helpers (the shared machine had under 2 GB of commit left): day-wise column reads of the base's
arrays (November rows only) and file-backed scratch arrays."""
import os, sys, time
sys.path.insert(0, "../2026-crash-reports")
import numpy as np
from c26 import DAY, rd

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = os.path.join(HERE, "tmp")
os.makedirs(TMP, exist_ok=True)
NOV = 30 * DAY
_COUNT = [0]


def cols_nov(name, cols, dtype=np.float16, n=10081, d0=0, d1=30):
    """Rows of days d0..d1-1 (within November) and the given columns, read one day at a time."""
    assert d1 <= 30
    out = np.empty(((d1 - d0) * DAY, len(cols)), dtype)
    for d in range(d0, d1):
        out[(d - d0) * DAY:(d - d0 + 1) * DAY] = rd(name, d * DAY, (d + 1) * DAY, dtype, n)[:, cols]
    return out


def scratch(tag, shape, dtype=np.float32, fill=np.nan):
    """File-backed array in tmp/ (does not use commit memory)."""
    _COUNT[0] += 1
    p = os.path.join(TMP, f"{tag}_{os.getpid()}_{_COUNT[0]}.npy")
    a = np.lib.format.open_memmap(p, mode="w+", dtype=dtype, shape=tuple(shape))
    if fill is not None:
        a[:] = fill
    return a


def retry(fn, tries=40, wait=20):
    """Run fn(); on MemoryError wait and try again (other jobs on the machine free memory in bursts)."""
    for i in range(tries):
        try:
            return fn()
        except MemoryError as e:
            print("memory error, waiting", i, str(e)[:80], flush=True)
            time.sleep(wait)
    return fn()


def drop(a):
    """Close and delete a scratch array (the caller must hold no other reference)."""
    p = a.filename
    a._mmap.close()
    try:
        os.remove(p)
    except OSError:
        pass
