"""The figure of results.md, from the curves stored by the single TEST run (work/test.json). TEST is not read.

  python 10_figure.py"""
import importlib

import tr

t7 = importlib.import_module("07_test")
T = tr.read_json(f"{tr.WORK}/test.json")["COL"]["10"]
t7.figure(T["curves"], f"{tr.HERE}/figure.png",
          f"Logged collisions with sensors, 1 Nov-31 Dec 2024 ({T['incidents']:,} incidents), decision at log + 10 min")
print("figure.png written")
