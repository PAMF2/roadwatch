"""Does the verifier still gain from more training days? Head (a), all negatives, fitted on a part of the train
span, precision on November (same measure as 06_verifier.py). Decides whether another month of training
candidates is worth scoring (plan addition 2).

  python 06b_learning_curve.py     -> work/learning_curve.json"""
import os

import numpy as np

from pc import WORK, DAY, write_json
import pv

ctr, Xtr = pv.load("train")
cva, Xva = pv.load("val")
y = ctr.c["la"]
day = ctr.day
full = pv.load_curve("val", "allneg")
R = {"all 40 days": {"la": pv.at_recall(full["st"], cva.den["col_cov"], "la").tolist()}}
for name, m in (("first 20 days", day < 20), ("last 20 days", day >= 20), ("every other day (20 days)", day % 2 == 0)):
    bst = pv.fit(Xtr, y, np.nonzero(m)[0])
    e = pv.evaluate(cva, pv.predict(bst, Xva))
    R[name] = {"la": e["fixed"]["la"], "minus_all": pv.compare(cva, full["st"], e["st"], "la")}
    print(name, np.round(e["fixed"]["la"], 3), "minus all 40 days at 5%:", round(R[name]["minus_all"]["diff"][2], 3),
          [round(R[name]["minus_all"]["lo"][2], 3), round(R[name]["minus_all"]["hi"][2], 3)], flush=True)
print("all 40 days", np.round(R["all 40 days"]["la"], 3))
write_json(os.path.join(WORK, "learning_curve.json"), R)
