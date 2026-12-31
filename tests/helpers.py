"""Shared by the tests: a temporary data folder and the saved equality case."""
import os
import shutil
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
FIXTURES = os.path.join(HERE, "fixtures")

from roadwatch import common  # noqa: E402


class TempData:
    """Point roadwatch's data folder at a fresh temporary folder for the length of a `with` block."""

    def __enter__(self):
        self.old = common.DATA
        self.dir = tempfile.mkdtemp(prefix="roadwatch_test_")
        common.DATA = self.dir
        return self.dir

    def __exit__(self, *exc):
        common.DATA = self.old
        shutil.rmtree(self.dir, ignore_errors=True)


class Selected:
    """Select a model of model/ by name (manifest_<name>.json) for the length of a `with` block."""

    def __init__(self, name):
        self.name = name

    def __enter__(self):
        self.old = os.environ.get("ROADWATCH_MANIFEST")
        os.environ["ROADWATCH_MANIFEST"] = self.name

    def __exit__(self, *exc):
        if self.old is None:
            del os.environ["ROADWATCH_MANIFEST"]
        else:
            os.environ["ROADWATCH_MANIFEST"] = self.old


def equality_case(data_dir, S, scores="expected.npz"):
    """Copy the saved live files into data_dir/live and return (day number, usual profile for that day as full
    arrays, expected scores [rows, own stations], first row, own station columns). `scores`: the file of the
    expected scores (expected.npz: the model of manifest_r2.json; expected_r3.npz: the default model)."""
    import datetime as dt
    from roadwatch.common import DAY, day_of
    with np.load(os.path.join(FIXTURES, "equality", "expected.npz")) as f:
        z = {k: f[k] for k in f.files}
    shutil.copytree(os.path.join(FIXTURES, "equality", "live"), os.path.join(data_dir, "live"))
    col = {int(s): i for i, s in enumerate(S.id.values)}
    ext = np.array([col[int(s)] for s in z["ext_ids"]])
    own = np.array([col[int(s)] for s in z["own_ids"]])
    r0 = int(z["row0"])
    usual = {}
    for k in ("speed", "occ", "flow", "spread"):
        a = np.full((DAY, len(S)), np.nan, np.float32)
        part = z["usual_" + k]
        a[r0:r0 + len(part), ext] = part
        usual[k] = a
    day = day_of(dt.datetime.strptime(str(z["date"]), "%Y%m%d"))
    if scores != "expected.npz":
        with np.load(os.path.join(FIXTURES, "equality", scores)) as f:
            return day, usual, f["scores"], r0, own
    return day, usual, z["scores"], r0, own
