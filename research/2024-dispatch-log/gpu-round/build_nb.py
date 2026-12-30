"""Builds colab/xt_gpu.ipynb (and colab/xt_gpu.py, the same cells as one script, used for the local SMOKE test).
Functions already tested in this folder (common.py, evalx.py) are copied into the notebook verbatim by source.

  python colab/build_nb.py
"""
import inspect
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import common
import evalx

NAME = sys.argv[1] if len(sys.argv) > 1 else "xt_gpu"
SRC = open(os.path.join(HERE, NAME + "_src.py"), encoding="utf-8").read()
copied = "\n\n".join(inspect.getsource(f) for f in (
    common.xyz, common.near_pairs, common.win_steps, common.paint, common.feature_names, common.features,
    evalx.measure, evalx.share, evalx.boot_share, evalx.ci, evalx.summary, evalx.rates, evalx.sparse_onsets,
    evalx.member, evalx.pick))
SRC = SRC.replace("# <<COPIED_FUNCTIONS>>", copied)
cells = []
for chunk in SRC.split("\n# %%")[0:]:
    chunk = chunk.lstrip("\n")
    if chunk.startswith(" [markdown]"):
        body = "\n".join(l[2:] if l.startswith("# ") else ("" if l == "#" else l)
                         for l in chunk.split("\n")[1:]).strip("\n")
        cells.append({"cell_type": "markdown", "metadata": {}, "source": body.splitlines(True)})
    else:
        body = chunk.strip("\n")
        if not body:
            continue
        cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                      "source": body.splitlines(True)})
nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": [], "gpuType": "T4"},
                                   "kernelspec": {"display_name": "Python 3", "name": "python3"},
                                   "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 0}
with open(os.path.join(HERE, NAME + ".ipynb"), "w", encoding="utf-8", newline="\n") as f:
    json.dump(nb, f, indent=1)
with open(os.path.join(HERE, NAME + ".py"), "w", encoding="utf-8", newline="\n") as f:
    f.write("\n\n".join("# %%\n" + "".join(c["source"]) for c in cells if c["cell_type"] == "code") + "\n")
print("cells", len(cells), "code", sum(c["cell_type"] == "code" for c in cells))
