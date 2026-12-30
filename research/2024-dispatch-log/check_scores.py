"""Integrity of the stored scores of a span (after a crash and resume): every step with a measured speed must
have a model score, block by block. Prints only counts of cells; no detection number.

  python check_scores.py test
"""
import sys

import numpy as np

from common import SPANS, mm
from evalx import load_score

span = sys.argv[1]
g0, g1 = SPANS[span]
V = mm("V")
bad = 0
for name in ("GB", "GBnf", "R2", "CA1"):
    S = load_score(name, span)
    miss = extra = 0
    for a in range(0, g1 - g0, 36):
        v = np.isfinite(np.asarray(V[g0 + a:g0 + a + 36]))
        z = np.isfinite(np.asarray(S[a:a + 36]))
        if name in ("GB", "GBnf"):
            miss += int((v & ~z).sum())
            extra += int((z & ~v).sum())
        else:                                   # rules: a block never written is all zero
            miss += int(v.any() and not (np.asarray(S[a:a + 36], np.float32) != 0).any())
    print(name, "measured steps without a score:", miss, "; scores without a measured step:", extra)
    bad += miss + extra
print("OK" if bad == 0 else "INCOMPLETE")
sys.exit(0 if bad == 0 else 1)
