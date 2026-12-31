# Step 3: verifier and hard-negative mining (fitted on 22 September - 31 October, numbers on November)

Candidate steps of the train span: 806,509; positive by (a) 237,973, by (b) 144,521. Verifier inputs: 185 (no log input). Mining: round 0 = all positives + a random tenth of the negatives; each round adds the highest-scored (out of fold) negatives not yet in, as many again. Reference of the last two columns: the first stage.

| stage | (a) at 1% found | (a) at 2% found | (a) at 5% found | (a) at 10% found | (b) at 1% | (b) at 2% | (b) at 5% | (b) at 10% | (a) at 5% minus reference [interval] | (b) at 5% minus reference |
|---|---|---|---|---|---|---|---|---|---|---|
| first stage (DetectorXT score) | 86.3% | 80.2% | 71.1% | 62.6% | 81.7% | 67.7% | 59.9% | 46.3% |  |  |
| verifier, mining round 0 (56,853 negatives) | 87.4% | 79.9% | 75.5% | 66.1% | 81.7% | 71.5% | 60.1% | 47.8% | +4.4 [+0.3, +8.4] | +0.2 [-4.2, +4.1] |
| verifier, mining round 1 (113,706 negatives) | 77.3% | 76.2% | 45.0% | 34.8% | 73.0% | 65.6% | 32.6% | 22.5% | -26.0 [-31.3, -20.7] | -27.2 [-31.5, -22.4] |
| control: 56,853 negatives at random | 85.8% | 82.3% | 73.5% | 65.7% | 75.3% | 71.2% | 59.7% | 48.0% | +2.5 [-0.8, +6.6] | -0.2 [-4.4, +4.1] |
| control: all 568,536 negatives at once | 83.9% | 80.5% | 76.1% | 67.0% | 71.1% | 67.5% | 59.9% | 47.8% | +5.0 [+1.1, +9.3] | +0.0 [-4.8, +4.7] |
| verifier, head (b) (collision label), chosen recipe | 84.4% | 80.9% | 76.1% | 67.0% | 76.8% | 73.6% | 64.2% | 51.9% | +5.0 [-0.1, +9.8] | +4.3 [-0.9, +8.7] |
| verifier, head (a or d) | 58.0% | 57.2% | 56.0% | 51.6% | 44.1% | 46.2% | 44.3% | 37.1% | -15.0 [-19.9, -10.1] | -15.6 [-19.7, -11.3] |
| variant: head (a) + log inputs (confirmation, not detection) | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | +28.9 [+25.7, +32.5] | +40.1 [+37.0, +43.8] |
| variant: head (b) + log inputs | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | +28.9 [+25.7, +32.5] | +40.1 [+37.0, +43.8] |

Mining stopped: best round 0. Best mined round minus round 0, precision (a) at 5% found: +0.0 points [+0.0, +0.0]; minus the same number of random negatives: +2.0 [-0.7, +4.4]; minus all negatives at once: -0.6 [-3.7, +2.5]. Recipe kept: **all negatives at once (mining does not beat it)**.

## Targets on November, verifier head (a), sensor inputs only

| target | reached on this span | threshold | events / day | (a) any incident | chance (a) | (b) collision | (c) strict | (d) queue | (a) or (d) | chance (a) or (d) | collisions found: coverable / all logged | traffic-affecting found (coverable) | all incidents found (coverable) | delay min: quartiles | fired before the log |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 90% under (a) | **no**: highest kept | 1.991 | 3.3 | 84.8% [78.2-91.3] | 22.4% | 72.7% [63.9-80.0] | 32.3% [24.2-41.9] | 72.7% [63.9-81.6] | 87.9% [82.7-93.3] | 43.9% | 1.08% [0.75-1.46] / 0.83% | 0.90% | 0.59% | 7 / 12 / 16 | 16.7% |
| 80% under (a) | yes | 1.547 | 11.4 | 80.1% [76.2-83.9] | 22.7% | 63.9% [58.8-69.7] | 25.8% [21.4-30.4] | 70.1% [64.2-75.3] | 85.3% [82.0-88.3] | 43.2% | 2.93% [2.43-3.47] / 2.26% | 2.55% | 1.73% | 4 / 11 / 16 | 16.1% |
| 70% under (a) | yes | 0.895 | 43.5 | 70.7% [68.8-72.8] | 20.4% | 52.3% [49.4-55.6] | 18.5% [16.6-20.7] | 64.3% [61.9-66.9] | 80.3% [78.3-82.3] | 38.5% | 8.46% [7.50-9.50] / 6.51% | 7.37% | 5.21% | 3 / 9 / 16 | 19.6% |
| 50% under (a) | yes | -0.079 | 169.0 | 51.2% [49.8-52.9] | 20.6% | 32.9% [31.3-34.6] | 9.5% [8.5-10.8] | 51.9% [50.1-54.0] | 67.0% [65.5-68.6] | 38.5% | 18.32% [17.01-19.65] / 14.10% | 16.65% | 12.83% | -1 / 7 / 15 | 26.0% |

## Targets on November, verifier head (b)

| target | reached on this span | threshold | events / day | (a) any incident | chance (a) | (b) collision | (c) strict | (d) queue | (a) or (d) | chance (a) or (d) | collisions found: coverable / all logged | traffic-affecting found (coverable) | all incidents found (coverable) | delay min: quartiles | fired before the log |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 90% under (b) | **no**: highest kept | 1.453 | 3.6 | 84.1% [76.7-91.8] | 20.1% | 77.6% [71.0-84.7] | 41.1% [34.8-47.5] | 80.4% [72.9-88.9] | 90.7% [84.7-96.3] | 39.1% | 1.22% [0.87-1.64] / 0.94% | 0.98% | 0.63% | 8 / 15 / 19 | 9.6% |
| 80% under (b) | **no**: highest kept | 1.453 | 3.6 | 84.1% [76.7-91.8] | 20.1% | 77.6% [71.0-84.7] | 41.1% [34.8-47.5] | 80.4% [72.9-88.9] | 90.7% [84.7-96.3] | 39.1% | 1.22% [0.87-1.64] / 0.94% | 0.98% | 0.63% | 8 / 15 / 19 | 9.6% |
| 70% under (b) | yes | 1.148 | 7.8 | 79.4% [75.3-84.2] | 20.1% | 70.8% [66.1-76.2] | 33.0% [28.7-38.5] | 73.8% [66.5-80.6] | 85.8% [81.9-89.7] | 39.1% | 2.37% [1.92-2.88] / 1.82% | 1.88% | 1.20% | 6 / 13 / 18 | 13.3% |
| 50% under (b) | yes | -0.023 | 61.3 | 66.0% [64.1-68.4] | 20.2% | 50.4% [47.7-53.4] | 16.7% [14.9-18.7] | 61.5% [59.0-64.2] | 77.3% [75.2-79.6] | 38.0% | 11.26% [10.20-12.45] / 8.67% | 9.86% | 6.80% | 3 / 10 / 16 | 19.5% |

## Targets on November under '(a) or (d)', verifier head (a or d)

| target | reached on this span | threshold | events / day | (a) any incident | chance (a) | (b) collision | (c) strict | (d) queue | (a) or (d) | chance (a) or (d) | collisions found: coverable / all logged | traffic-affecting found (coverable) | all incidents found (coverable) | delay min: quartiles | fired before the log |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 90% under (a or d) | yes | 2.623 | 12.5 | 59.2% [54.3-64.6] | 22.6% | 47.5% [43.1-52.6] | 12.3% [9.4-15.5] | 85.3% [81.6-89.1] | 90.4% [88.0-93.1] | 45.0% | 2.41% [1.91-3.05] / 1.86% | 2.06% | 1.38% | -1 / 14 / 21 | 25.8% |
| 80% under (a or d) | yes | 1.873 | 51.3 | 53.7% [51.6-55.9] | 21.8% | 39.2% [36.7-41.9] | 10.4% [8.8-12.1] | 71.8% [68.7-74.7] | 80.2% [78.1-82.2] | 44.1% | 7.32% [6.39-8.28] / 5.63% | 6.46% | 4.59% | -0 / 10 / 17 | 24.7% |
| 70% under (a or d) | yes | 1.071 | 164.2 | 46.2% [44.5-48.1] | 21.5% | 30.5% [28.7-32.5] | 7.4% [6.4-8.6] | 58.8% [57.6-60.1] | 70.7% [69.4-71.9] | 43.3% | 15.92% [14.45-17.37] / 12.26% | 14.41% | 10.92% | -8 / 7 / 15 | 32.4% |
| 50% under (a or d) | yes | -0.159 | 926.4 | 30.1% [29.2-31.1] | 20.9% | 17.1% [16.4-17.8] | 2.8% [2.5-3.1] | 39.6% [38.5-40.5] | 51.5% [50.2-52.5] | 41.7% | 36.19% [33.30-38.86] / 27.87% | 34.05% | 28.73% | -24 / 0 / 11 | 48.0% |

The first stage alone under '(a) or (d)':

| target | reached on this span | threshold | events / day | (a) any incident | chance (a) | (b) collision | (c) strict | (d) queue | (a) or (d) | chance (a) or (d) | collisions found: coverable / all logged | traffic-affecting found (coverable) | all incidents found (coverable) | delay min: quartiles | fired before the log |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 90% under (a or d) | **no**: highest kept | 5.465 | 4.8 | 83.9% [77.3-90.2] | 17.1% | 72.7% [67.6-78.5] | 37.8% [30.4-44.1] | 74.1% [68.0-80.9] | 88.8% [82.9-94.9] | 38.3% | 1.39% [1.15-1.62] / 1.07% | 1.15% | 0.74% | 7 / 14 / 21 | 14.4% |
| 80% under (a or d) | yes | 4.613 | 22.0 | 71.1% [67.6-74.4] | 18.3% | 59.8% [56.7-63.0] | 28.3% [25.4-31.2] | 67.0% [64.0-69.8] | 80.2% [77.4-82.9] | 36.5% | 5.01% [4.48-5.56] / 3.86% | 4.30% | 2.82% | 5 / 12 / 18 | 18.0% |
| 70% under (a or d) | yes | 3.232 | 96.1 | 56.9% [54.5-59.0] | 18.2% | 39.5% [37.0-42.0] | 16.5% [15.0-18.3] | 57.2% [54.7-59.6] | 70.5% [68.2-72.8] | 35.0% | 13.23% [12.07-14.34] / 10.19% | 11.82% | 8.59% | 2 / 9 / 16 | 21.1% |
| 50% under (a or d) | yes | 1.678 | 668.5 | 31.9% [30.9-33.0] | 18.7% | 18.8% [18.0-19.6] | 4.3% [3.9-4.7] | 38.8% [37.5-40.0] | 50.5% [49.3-51.7] | 36.9% | 32.96% [30.38-35.16] / 25.38% | 30.67% | 25.13% | -16 / 4 / 13 | 40.7% |

Precision '(a) or (d)' at 1 / 2 / 5 / 10% of coverable collisions found: head (a or d) 86.9% / 89.4% / 83.2% / 76.9%; first stage 88.6% / 84.7% / 80.2% / 73.9%; difference at 5%: +3.1 points [-0.7, +7.3].

## Variant with log inputs, head (a) (apart: it may fire on what the log already holds)

| target | reached on this span | threshold | events / day | (a) any incident | chance (a) | (b) collision | (c) strict | (d) queue | (a) or (d) | chance (a) or (d) | collisions found: coverable / all logged | traffic-affecting found (coverable) | all incidents found (coverable) | delay min: quartiles | fired before the log |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 90% under (a) | yes | -0.744 | 356.8 | 91.4% [90.6-92.2] | 21.7% | 52.8% [51.5-54.0] | 11.8% [10.9-12.7] | 58.0% [56.9-59.2] | 95.1% [94.6-95.7] | 40.8% | 45.36% [41.67-48.62] / 34.93% | 42.65% | 35.96% | 1 / 4 / 14 | 14.2% |
| 80% under (a) | yes | -0.744 | 356.8 | 91.4% [90.6-92.2] | 21.7% | 52.8% [51.5-54.0] | 11.8% [10.9-12.7] | 58.0% [56.9-59.2] | 95.1% [94.6-95.7] | 40.8% | 45.36% [41.67-48.62] / 34.93% | 42.65% | 35.96% | 1 / 4 / 14 | 14.2% |
| 70% under (a) | yes | -1.027 | 416.9 | 79.6% [78.4-81.0] | 22.2% | 45.7% [44.6-47.0] | 10.0% [9.3-10.9] | 55.4% [54.2-56.5] | 88.0% [87.2-88.8] | 41.8% | 45.23% [41.63-48.47] / 34.83% | 42.52% | 35.88% | 0 / 4 / 13 | 17.4% |
| 50% under (a) | yes | -1.415 | 659.8 | 53.2% [51.9-54.8] | 22.4% | 30.1% [29.1-31.3] | 6.0% [5.5-6.6] | 47.2% [45.9-48.3] | 69.3% [68.2-70.4] | 42.4% | 45.15% [41.64-48.17] / 34.77% | 42.46% | 35.93% | -3 / 4 / 13 | 28.3% |

## Inputs with the largest gain (head a)

`gb0`, `district`, `tod`, `gb_p-1`, `lanes`, `gb_p-2`, `gb_p+2`, `dist_p+6`, `dow`, `gb_p+1`, `ncand_cor24`, `dist_p-6`, `ncand_cor0`, `pq0`, `gbmax3_dn1`, `dist_p+3`, `dist_p-3`, `q6`, `ncand_dn24`, `qr_past_head`, `rec_slow75`, `ff`, `gbmax3_up1`, `gb_p-3`, `dv_past_head`
