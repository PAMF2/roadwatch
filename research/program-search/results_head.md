**In short** (written after the sealed score, 2026-12-30 21:40 UTC). A loop of 22 candidate programs (7 seeds,
15 changes or recombinations) under one fixed evaluator did **not** find a detector better than the boosting
baseline recipe. On the search split the best candidate was 0.7 point above the boosting seed (26.75 against
26.09), inside the noise. On the sealed days (1-14 Dec, district 04, 705 collisions, thresholds from
validation) the frozen candidate `c_013` detected 36.9 / 25.4 / 15.6% of collisions at the day / week / month
levels against 33.3 / 27.8 / 18.2% for the boosting seed: mean 25.96 against 26.43. Paired differences:
day +3.5 (0.0 to +6.9), week -2.4 (-5.2 to +0.4), month -2.6 (-4.6 to -0.5): not shown to be better at the day
and week levels, **worse at the month level**. Both boosters are far above the classic rules at the week and
month levels (R1 19.3 / 9.9%) and far above the no-skill lines. Every detector exceeded its false-alarm target
in December (frozen candidate 1.29, 1.45 and 1.15 times the target). At equal false-alarm rate on the sealed days (curves of `figure.png`) the boosting
seed lies above the frozen candidate over the whole range; the frozen candidate's +3.5 at the day level comes
from where the two validation thresholds landed, not from a better curve. High-precision report (section 4):
90% and 80% precision were not reachable on validation; the 70% setting gave 77% precision on the sealed days
with 4.4 events per day and 7% of collisions found; the 50% setting gave 61%, 10.9 events per day, 13% found.

