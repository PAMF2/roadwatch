"""May only: choose thresholds, persistence and 'the model'; write frozen.json and a dress rehearsal of the report."""
import os

import pandas as pd

from common import Store, Evaluator, WORK, ROOT, LEAD, write_json, write_text, threshold_grid
from report import available, detector_scores, curve, choose, full_report, figure

st = Store()
ev = Evaluator(st, "val")
frozen = {"detectors": {}, "grids": {}, "chosen_on": "validation span, 1-31 May 2017"}
for d in available():
    S = detector_scores(st, d, "val")
    grid = threshold_grid(S[LEAD:])
    cp = os.path.join(WORK, f"valcurve_{d}.csv")
    if not os.path.exists(cp):
        curve(ev, S, grid).to_csv(cp, index=False, lineterminator="\n", float_format="%.17g")
    cv = pd.read_csv(cp, float_precision="round_trip")
    frozen["detectors"][d] = choose(cv)
    frozen["grids"][d] = [float(x) for x in grid]
    print(d, {t: (round(v["val_share"], 3), round(v["val_fa_rate"], 3), v["k"]) for t, v in
              frozen["detectors"][d].items()}, flush=True)
cands = [d for d in ("GB", "GBown", "CNN") if d in frozen["detectors"]]
frozen["model"] = max(cands, key=lambda d: frozen["detectors"][d]["week"]["val_share"])
write_json(os.path.join(ROOT, "frozen.json"), frozen)
md, J, curves = full_report(st, "val", frozen, "validation")
write_text(os.path.join(ROOT, "validation.md"),
           "Dress rehearsal on May. The thresholds were chosen on this same month, so these numbers are optimistic; "
           "they are not the result.\n\n" + md)
write_json(os.path.join(WORK, "validation.json"), J)
figure(curves, J, frozen, os.path.join(ROOT, "figure_val.png"),
       "May 2017 (validation, optimistic): collisions detected vs false alarms")
print("model =", frozen["model"])
