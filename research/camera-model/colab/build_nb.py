"""train_src.py (cells separated by '# %%' lines) -> train.ipynb. The notebook is generated: edit train_src.py."""
import json, os
here = os.path.dirname(os.path.abspath(__file__))
cells, cur = [], None
for line in open(here + "/train_src.py", encoding="utf-8").read().split("\n"):
    if line.startswith("# %%"):
        cur = {"md": "[markdown]" in line, "lines": []}; cells.append(cur)
    elif cur is not None:
        cur["lines"].append(line)
out = []
for c in cells:
    text = "\n".join(c["lines"]).strip("\n")
    if not text: continue
    if c["md"]:
        text = "\n".join(l[2:] if l.startswith("# ") else l.lstrip("#") for l in text.split("\n"))
        out.append({"cell_type": "markdown", "metadata": {}, "source": text.splitlines(keepends=True)})
    else:
        out.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": text.splitlines(keepends=True)})
nb = {"cells": out, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4", "provenance": []},
                                 "kernelspec": {"display_name": "Python 3", "name": "python3"}, "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open(here + "/train.ipynb", "w", encoding="utf-8", newline="\n"), indent=1)
print("cells", len(out), "".join(c["cell_type"][0] for c in out))
