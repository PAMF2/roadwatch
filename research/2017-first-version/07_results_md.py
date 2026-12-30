"""results.md = hand-written reading of the numbers (results_head.md) + the tables produced by 04_test.py."""
import os

from common import ROOT, WORK, write_text

head = open(os.path.join(ROOT, "results_head.md"), encoding="utf-8").read()
tables = open(os.path.join(WORK, "results_tables.md"), encoding="utf-8").read()
write_text(os.path.join(ROOT, "results.md"), head.rstrip("\n") + "\n\n---\n\n" + tables.rstrip("\n") + "\n")
