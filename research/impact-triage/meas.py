"""Measures of plan section 6, with intervals from resampling blocks (calendar days in 2024, hours in 2026)."""
import numpy as np

B_DEFAULT = 2000
FRACS = (0.01, 0.05, 0.10)
COVER = (0.5, 0.8)


def order_of(score, seed=7):
    """Indices from the highest score down; ties in random order (fixed seed); NaN last."""
    s = np.where(np.isfinite(score), score, -np.inf)
    rnd = np.random.default_rng(seed).random(len(s))
    return np.lexsort((rnd, -s))


def weights(block, B=B_DEFAULT, seed=11):
    """[B + 1, n] weights: row 0 = the data as they are, rows 1.. = resamples of blocks with replacement."""
    u, inv = np.unique(block, return_inverse=True)
    rng = np.random.default_rng(seed)
    W = np.empty((B + 1, len(block)), np.float32)
    W[0] = 1.0
    for b in range(B):
        W[b + 1] = np.bincount(rng.integers(0, len(u), len(u)), minlength=len(u))[inv]
    return W, len(u)


def curve_stats(y, order, W, nblocks, fracs=FRACS, cover=COVER):
    """For one ranking: share of sum(y) held by the top fracs of incidents [B+1, len(fracs)], and incidents per block
    needed from the top of the list to hold the cover shares of sum(y) [B+1, len(cover)]."""
    ys = y[order].astype(np.float64)
    top = np.empty((W.shape[0], len(fracs)))
    need = np.empty((W.shape[0], len(cover)))
    for b in range(W.shape[0]):
        w = W[b, order].astype(np.float64)
        cw = np.cumsum(w)
        cy = np.cumsum(w * ys)
        tot = cy[-1]
        for i, f in enumerate(fracs):
            k = np.searchsorted(cw, f * cw[-1], side="right")
            top[b, i] = cy[k - 1] / tot if k > 0 else 0.0
        for i, c in enumerate(cover):
            hit = np.nonzero(cy >= c * tot)[0]
            need[b, i] = cw[hit[0]] / nblocks if len(hit) else np.nan
    return top, need


def fmt(v, lo, hi, nd=1, pct=True):
    k = 100.0 if pct else 1.0
    return f"{k * v:.{nd}f} ({k * lo:.{nd}f} to {k * hi:.{nd}f})"


def summ(a, pct=True, nd=1):
    """Row 0 = estimate, rows 1.. = resamples -> 'v (lo to hi)'."""
    a = np.asarray(a, float)
    r = a[1:][np.isfinite(a[1:])]
    lo, hi = (np.percentile(r, 2.5), np.percentile(r, 97.5)) if len(r) else (np.nan, np.nan)
    return fmt(a[0], lo, hi, nd, pct)


def triple(a):
    a = np.asarray(a, float)
    r = a[1:][np.isfinite(a[1:])]
    lo, hi = (np.percentile(r, 2.5), np.percentile(r, 97.5)) if len(r) else (np.nan, np.nan)
    return [float(a[0]), float(lo), float(hi)]


def flag_stats(flag, major, y, W, nblocks):
    """A flagged set: precision, recall, flagged per block, share of sum(y) held. Each [B+1]."""
    f = flag.astype(np.float64)
    m = major.astype(np.float64)
    Wd = W.astype(np.float64)
    nf = Wd @ f
    tp = Wd @ (f * m)
    with np.errstate(invalid="ignore", divide="ignore"):
        return {"precision": tp / nf, "recall": tp / (Wd @ m), "per_block": nf / nblocks, "share": (Wd @ (f * y)) / (Wd @ y),
                "n": float(f.sum())}
