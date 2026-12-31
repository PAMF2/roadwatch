"""Main pipeline between the verifier with context inputs ('ctx') and without ('nc'): the higher skill (a) at
5% of coverable collisions found on November (plan addition 3). Reads work/chance_val.json.

  python 06e_choose.py    -> work/main.json"""
import json
import os

from pc import WORK, write_json
from pe import RECALL_PTS

c = json.load(open(os.path.join(WORK, "chance_val.json")))
i = RECALL_PTS.index(0.05)
sk = {"ctx": c["verifier head (a)"]["skill"][i][0], "nc": c["verifier head (a_nc)"]["skill"][i][0],
      "first stage": c["first stage"]["skill"][i][0]}
main = "nc" if sk["nc"] > sk["ctx"] else "ctx"
write_json(os.path.join(WORK, "main.json"), {"main": main, "skill_a_at_5pct_found": sk})
print(main, sk)
