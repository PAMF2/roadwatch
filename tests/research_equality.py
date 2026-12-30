"""Proof that roadwatch scores like the research scorer (`score_live.py`), and the maker of the saved fixture.

Needs the research folder (not part of this product), the folder of collected live files and the archive folder:

  python tests/research_equality.py --research DIR --live DIR --archive DIR [--write-fixture]

What it does: copies the live files to a temporary folder; runs the research scorer on them in its own process
(its state and alarm files are redirected to the temporary folder, the research folder is only read); builds the
usual profile with `roadwatch/profile.py` from the raw archive files, for the same archive days as the research
scorer used (it records them); runs roadwatch on the same live files; compares the usual profiles, every score
and the alarm lists (day / week / month, and the research "confirmed_pXX" against roadwatch's "confirmed").
The model in `model/` must be the one the research scorer runs.
`--write-fixture` also saves a small case (district 5, two hours) with the research scorer's scores to
`tests/fixtures/equality/`, which `tests/test_equality.py` checks without the research folder.
"""
import argparse
import datetime as dt
import glob
import gzip
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

RESEARCH_RUN = r"""
import os, sys
sys.path.insert(0, os.environ["RW_RESEARCH"])
import score_live
score_live.STATE = os.path.join(os.environ["RW_TMP"], "live_state")
score_live.ALARMS = os.path.join(os.environ["RW_TMP"], "alarms.jsonl")
score_live.LIVE = os.environ["RW_TMP"]                 # it reads LIVE/data/D*_*.gz
os.makedirs(score_live.STATE, exist_ok=True)
score_live._update()
"""


def run_research(research, tmp):
    """Run the research scorer once on tmp/data/*.gz; its outputs go to tmp/live_state and tmp/alarms.jsonl."""
    env = dict(os.environ, RW_RESEARCH=research, RW_TMP=tmp, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8",
               NUMBA_NUM_THREADS="2", OMP_NUM_THREADS="2")
    subprocess.run([sys.executable, "-c", RESEARCH_RUN], check=True, env=env, cwd=tmp)


def run_roadwatch(tmp, usual_by_day):
    """Run one roadwatch cycle on tmp/live/*.gz with the given usual profiles. Returns the detector."""
    from roadwatch import common, detect
    common.DATA = tmp
    det = detect.Detector(download=False)
    det._usual = dict(usual_by_day)
    det.update()
    return det


def compare(research, live, archive, limit=None, write_fixture=False):
    from roadwatch import common
    from roadwatch.common import DAY, read_jsonl
    out = {}
    with tempfile.TemporaryDirectory(prefix="roadwatch_eq_", ignore_cleanup_errors=True) as tmp:
        ra, rb = os.path.join(tmp, "research"), os.path.join(tmp, "roadwatch")
        os.makedirs(os.path.join(ra, "data"))
        os.makedirs(os.path.join(rb, "live"))
        files = sorted(glob.glob(os.path.join(live, "D*_*.gz")))
        if limit:
            stamps = sorted({os.path.basename(f)[4:18] for f in files})[:limit]
            files = [f for f in files if os.path.basename(f)[4:18] in stamps]
        for f in files:
            shutil.copy(f, os.path.join(ra, "data"))
            shutil.copy(f, os.path.join(rb, "live"))
        out["live_files"] = len(files)
        run_research(research, ra)
        # the usual profiles: research's own, and roadwatch's built from the raw archive for the same days
        from roadwatch import profile
        from roadwatch.model import load_stations
        S, arch = load_stations(), profile.Archive([archive])
        theirs, mine, pw, pn = {}, {}, 0.0, 0
        for p in sorted(glob.glob(os.path.join(ra, "live_state", "usual_*.npz"))):
            with np.load(p) as z:
                u = {k: z[k] for k in profile.KEYS}
                used = json.loads(str(z["used"]))
            day = common.day_of(dt.datetime.strptime(os.path.basename(p)[6:14], "%Y%m%d"))
            theirs[day] = u
            if not any(os.path.basename(f)[4:12] == os.path.basename(p)[6:14] for f in files):
                continue                              # a day without live data: no profile is needed
            mine[day], _ = profile.build(day, S, arch, download=False, use={
                int(k): [dt.date.fromisoformat(x) for x in v] for k, v in used.items()})
            for k in profile.KEYS:
                a, b = u[k], mine[day][k]
                pn += int((np.isnan(a) != np.isnan(b)).sum())
                both = np.isfinite(a) & np.isfinite(b)
                pw = max(pw, float(np.abs(a[both] - b[both]).max()))
            out.setdefault("profile_days", {})[os.path.basename(p)[6:14]] = used["4"]
        out.update({"largest_profile_difference": pw, "profile_cells_missing_in_one": pn})
        data0 = common.DATA
        det = run_roadwatch(rb, mine)
        common.DATA = data0
        worst, cells, mismatch = 0.0, 0, 0
        for p in sorted(glob.glob(os.path.join(ra, "live_state", "score_*.npy"))):
            a = np.load(p)
            q = os.path.join(rb, "state", os.path.basename(p))
            b = np.load(q) if os.path.exists(q) else np.full(a.shape, np.nan, np.float32)
            fa, fb = np.isfinite(a), np.isfinite(b)
            mismatch += int((fa != fb).sum())
            both = fa & fb
            cells += int(both.sum())
            if both.any():
                worst = max(worst, float(np.abs(a[both] - b[both]).max()))
        out.update({"scores_compared": cells, "scored_by_one_only": mismatch, "largest_score_difference": worst})
        key = lambda x: (x["station"], x["time"], "confirmed" if x["level"].startswith("confirmed") else x["level"])
        A = {key(x) for x in read_jsonl(os.path.join(ra, "alarms.jsonl"))}
        B = {key(x) for x in read_jsonl(os.path.join(rb, "alarms.jsonl"))}
        out.update({"alarms_research": len(A), "alarms_roadwatch": len(B), "alarms_in_both": len(A & B),
                    "confirmed_research": sum(k[2] == "confirmed" for k in A),
                    "confirmed_roadwatch": sum(k[2] == "confirmed" for k in B),
                    "confirmed_in_both": sum(k[2] == "confirmed" for k in A & B)})
        if write_fixture:
            out["fixture"] = _write_fixture(ra, det, files)
    return out


def _write_fixture(ra, det, files, district=5, steps=24):
    """Save a small case: the live rows that district 5 needs for `steps` steps, the research scorer's usual
    profile for those stations and steps, and the research scorer's scores."""
    from roadwatch import common, features
    from roadwatch.common import DAY, HIST
    S = det.S
    own = np.nonzero(S.district.values == district)[0]
    ext = features.block_columns(own, S)
    ids = set(S.id.values[ext].astype(str).tolist())
    stamps = sorted({os.path.basename(f)[4:18] for f in files})[:steps]
    dst = os.path.join(HERE, "fixtures", "equality")
    shutil.rmtree(dst, ignore_errors=True)
    os.makedirs(os.path.join(dst, "live"))
    for f in files:
        name = os.path.basename(f)
        if name[4:18] not in stamps:
            continue
        lines = gzip.open(f, "rt", encoding="utf-8").read().split("\n")
        keep = [lines[0]] + [ln for ln in lines[1:] if ln.split(",", 1)[0] in ids]
        if len(keep) > 1:
            with open(os.path.join(dst, "live", name), "wb") as g:
                g.write(gzip.compress(("\n".join(keep) + "\n").encode("utf-8"), mtime=0))
    # the research scorer again, on exactly these files
    with tempfile.TemporaryDirectory(prefix="roadwatch_fx_", ignore_cleanup_errors=True) as tmp:
        shutil.copytree(os.path.join(dst, "live"), os.path.join(tmp, "data"))
        research = os.environ.get("RW_RESEARCH_DIR")
        run_research(research, tmp)
        date = stamps[0][:8]
        sc = np.load(os.path.join(tmp, "live_state", f"score_{date}.npy"))
        s0 = common.step_of(dt.datetime.strptime(stamps[0], "%Y%m%d%H%M%S")) % DAY
        r0, r1 = max(s0 - HIST - 2, 0), s0 + steps
        with np.load(os.path.join(tmp, "live_state", f"usual_{date}.npz")) as z:
            usual = {"usual_" + k: z[k][r0:r1][:, ext] for k in ("speed", "occ", "flow", "spread")}
        np.savez_compressed(os.path.join(dst, "expected.npz"), date=date, row0=r0, own_ids=S.id.values[own],
                            ext_ids=S.id.values[ext], scores=sc[r0:r1][:, own], **usual)
        return {"steps": steps, "stations": int(len(own)), "scores": int(np.isfinite(sc[r0:r1][:, own]).sum())}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--research", required=True)
    ap.add_argument("--live", required=True)
    ap.add_argument("--archive", required=True)
    ap.add_argument("--limit", type=int, help="use only the first N time stamps")
    ap.add_argument("--write-fixture", action="store_true")
    a = ap.parse_args()
    os.environ["RW_RESEARCH_DIR"] = a.research
    r = compare(a.research, a.live, a.archive, a.limit, a.write_fixture)
    print(json.dumps(r, indent=1))
    ok = (r["largest_score_difference"] <= 1e-6 and r["scored_by_one_only"] == 0 and r["scores_compared"] > 0
          and r["alarms_research"] == r["alarms_roadwatch"] == r["alarms_in_both"])
    print("EQUAL to 1e-6" if ok else "NOT EQUAL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
