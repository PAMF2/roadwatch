"""Corridor channels for the districts of NX_DISTS, days 1-30 Nov only.   NX_DISTS=4,7,12 python 12_fill.py"""
import time

import nx
from nx import Data, train_data

t = time.time()
D = Data(nx.DISTS)
D.fill(0, 30)
print("districts", nx.DISTS, "stations", len(D.own), "days filled", int(D.done.sum()), "s", round(time.time() - t), flush=True)
