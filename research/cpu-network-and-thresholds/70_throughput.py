"""Throughput on this CPU (plan.md section 6): station-steps scored per second, input building included.
  NX_THREADS=4 python 70_throughput.py <network name> [base model file]
Two modes for the network: "live" = one new 5-minute step for every station (the last 19 steps are read each time);
"batch" = a whole day at once (the convolutions share work between steps)."""
import os
import sys
import time

import numpy as np
import torch

import nx
import final
from nx import WORK, DAY, HISTW, Data, Net, span_idx, write_json

D = Data(nx.DISTS)
name = sys.argv[1]
net = Net()
net.load_state_dict(torch.load(os.path.join(WORK, f"net_{name}_{D.tag}.pt")))
net.eval()
v0, v1 = span_idx("val")
out = {"threads": int(nx.NTHREADS), "stations": len(D.own)}
# live mode: 12 consecutive steps of 23 Nov, each scored on its own for all stations of the district
g = v0 + DAY + 8 * 12
t = time.time()
n = 0
with torch.no_grad():
    for k in range(12):
        for a in range(0, len(D.own), 512):
            so = np.arange(a, min(a + 512, len(D.own)))
            x, st = D.block(g + k, g + k + 1, so)
            net(x, st)
            n += len(so)
out["network_live_mode_station_steps_per_s"] = round(n / (time.time() - t))
t = time.time()
v = nx.score_own(net, D, v0 + DAY, v0 + 2 * DAY)
out["network_batch_mode_station_steps_per_s"] = round(v.size / (time.time() - t))
if len(sys.argv) > 2:
    t = time.time()
    gsc = final.gb_scores(D, sys.argv[2], v0 + DAY, v0 + 2 * DAY)
    out["base_booster_scored_steps_per_s"] = round(float(np.isfinite(gsc).sum()) / (time.time() - t))
    out["base_booster_station_steps_per_s"] = round(gsc.size / (time.time() - t))
out["needed_live"] = "10,000 stations per 5 minutes = 33 station-steps per s"
write_json(os.path.join(WORK, "throughput.json"), out)
print(out)
