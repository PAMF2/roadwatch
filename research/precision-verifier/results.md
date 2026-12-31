# Precision of the freeway incident detector: verifier, mining, synthetic incidents, stopping rule

Sealed month: **August 2024**, opened once (2026-12-30 19:37:34) with `frozen.json` (thresholds set on November 2024). Train 22 September - 31 October 2024; validation November 2024. 8 districts, 8,601 mainline sensors (6,943 measuring at least half of August). Truth: the complete highway patrol dispatch log. Definitions: `plan.md` section 2 and addition 1. Every number here is written by `11_report.py` from the stored results.

August: 15398 collisions logged (11682 coverable = a measuring sensor of the route within 3 km), 22346 traffic-affecting incidents (16938 coverable), 42680 incidents of any type (31921 coverable). Candidate steps (first-stage score >= 1.0): 611,375; all of them as events: 1599 per day, precision (a) 25.0%, (b) 12.7%; they find 48.6% of the coverable collisions (the ceiling of the pipeline).

(a) = any logged incident on the route within 3 km, 30 min before to 60 after the event; (b) = a collision, same window; (c) = a collision within 800 m, event 5 min before to 30 after its log; (d) = an incident up to 10 km downstream of the head of the queue, 120 min before to 60 after. Chance = the same events against the log moved by whole weeks. Intervals: bootstrap over days, 95%.

Frozen pipeline: first-stage score >= 1.0 -> verifier (all sensor inputs; fitted on 22 September - 31 October and July 2024) -> fire at score >= threshold -> alarm -> event. Second line: the verifier with no clock or place inputs.

## In short (August, sealed; main variant)

- **90% under (a)**: on November not reached (highest setting kept); on August 90.3% [84.4-95.6] (at the target, but the interval reaches below it; chance 23.8%), 4.6 events per day in the 8 districts, finding 1.90% of the coverable collisions (1.44% of all logged), 1.46% of the coverable traffic-affecting incidents and 0.88% of the coverable incidents of any type. First stage alone at its own November threshold: 75.0% [67.7-82.9], 3.7 events per day, 1.20% of coverable collisions.
- **80% under (a)**: on November reached; on August 79.5% [75.8-82.7] (below the target, which is inside the interval; chance 20.9%), 18.3 events per day in the 8 districts, finding 5.62% of the coverable collisions (4.26% of all logged), 4.41% of the coverable traffic-affecting incidents and 2.77% of the coverable incidents of any type. First stage alone at its own November threshold: 76.6% [70.7-82.6], 8.8 events per day, 2.64% of coverable collisions.
- **70% under (a)**: on November reached; on August 73.1% [70.6-75.3] (above the target, interval too; chance 20.4%), 48.9 events per day in the 8 districts, finding 11.03% of the coverable collisions (8.37% of all logged), 9.06% of the coverable traffic-affecting incidents and 6.16% of the coverable incidents of any type. First stage alone at its own November threshold: 67.5% [63.8-70.5], 35.7 events per day, 8.11% of coverable collisions.
- **50% under (a)**: on November reached; on August 52.6% [50.9-54.1] (above the target, interval too; chance 19.1%), 188.8 events per day in the 8 districts, finding 21.42% of the coverable collisions (16.25% of all logged), 18.86% of the coverable traffic-affecting incidents and 14.33% of the coverable incidents of any type. First stage alone at its own November threshold: 50.8% [48.7-52.8], 154.4 events per day, 18.87% of coverable collisions.
- **90% under (b)**: on November not reached (highest setting kept); on August 84.5% [77.4-90.5] (below the target, which is inside the interval; chance 13.7%), 2.7 events per day in the 8 districts, finding 1.10% of the coverable collisions (0.84% of all logged), 0.81% of the coverable traffic-affecting incidents and 0.47% of the coverable incidents of any type. First stage alone at its own November threshold: 69.9% [61.9-78.7], 3.3 events per day, 1.08% of coverable collisions.
- **80% under (b)**: on November reached; on August 79.6% [73.2-85.3] (below the target, which is inside the interval; chance 11.0%), 5.2 events per day in the 8 districts, finding 1.99% of the coverable collisions (1.51% of all logged), 1.51% of the coverable traffic-affecting incidents and 0.91% of the coverable incidents of any type. First stage alone at its own November threshold: 69.8% [61.7-79.3], 3.7 events per day, 1.20% of coverable collisions.
- **70% under (b)**: on November reached; on August 74.4% [70.7-78.4] (above the target, interval too; chance 11.1%), 12.6 events per day in the 8 districts, finding 4.55% of the coverable collisions (3.45% of all logged), 3.50% of the coverable traffic-affecting incidents and 2.11% of the coverable incidents of any type. First stage alone at its own November threshold: 68.1% [61.3-75.5], 6.0 events per day, 1.85% of coverable collisions.
- **50% under (b)**: on November reached; on August 49.8% [47.6-51.5] (below the target, which is inside the interval; chance 8.9%), 67.4 events per day in the 8 districts, finding 13.97% of the coverable collisions (10.60% of all logged), 11.38% of the coverable traffic-affecting incidents and 7.53% of the coverable incidents of any type. First stage alone at its own November threshold: 46.9% [44.1-49.4], 50.8 events per day, 10.26% of coverable collisions.
- **90% under (a or d)**: on November reached; on August 91.5% [87.8-94.7] (at the target, but the interval reaches below it; chance 44.9%), 11.4 events per day in the 8 districts, finding 2.47% of the coverable collisions (1.88% of all logged), 2.01% of the coverable traffic-affecting incidents and 1.27% of the coverable incidents of any type. First stage alone at its own November threshold: 87.6% [81.8-93.1], 5.2 events per day, 1.66% of coverable collisions.
- **80% under (a or d)**: on November reached; on August 85.3% [83.2-87.2] (above the target, interval too; chance 42.7%), 51.7 events per day in the 8 districts, finding 9.56% of the coverable collisions (7.25% of all logged), 7.92% of the coverable traffic-affecting incidents and 5.34% of the coverable incidents of any type. First stage alone at its own November threshold: 78.6% [75.2-82.1], 24.5 events per day, 5.98% of coverable collisions.
- **70% under (a or d)**: on November reached; on August 74.4% [72.8-76.1] (above the target, interval too; chance 41.7%), 153.9 events per day in the 8 districts, finding 18.17% of the coverable collisions (13.79% of all logged), 15.43% of the coverable traffic-affecting incidents and 11.34% of the coverable incidents of any type. First stage alone at its own November threshold: 69.4% [67.5-71.1], 104.7 events per day, 15.49% of coverable collisions.
- **50% under (a or d)**: on November reached; on August 52.1% [51.4-52.8] (above the target, interval too; chance 42.2%), 992.5 events per day in the 8 districts, finding 40.36% of the coverable collisions (30.62% of all logged), 37.12% of the coverable traffic-affecting incidents and 30.51% of the coverable incidents of any type. First stage alone at its own November threshold: 50.9% [50.1-51.7], 663.1 events per day, 34.36% of coverable collisions.

**When it fires.** At the 80% level under (a) the event comes 11 minutes (median; quartiles 6-16) after the logged minute of the matched collision; 13.3% of the matched events fire before that minute, and 92.5% of the events true by (a) already had an incident in the log when they fired (at the strictest level: 94.6%). So at high precision the events mostly confirm, from the traffic, what the dispatch log already holds; they rarely come first.

## August, sealed: targets under (a), verifier head (a)

| target (set on November) | reached on November | November: (a) / (b) / (a or d); events | events per day, 8 districts | (a) any incident | chance (a) | (b) collision | chance (b) | (c) strict | (d) queue | (a) or (d) | chance (a or d) | collisions found: coverable / all logged | traffic-affecting found (coverable) | any incident found (coverable) | delay to the collision log, min (quartiles) | fired before the collision was logged | (a)-true events already in the log when fired |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 90% under (a) | **no** (highest kept) | 84.7% / 73.4% / 88.7%; 4.1 per day | 4.6 [3.7-5.5] | 90.3% [84.4-95.6] | 23.8% | 79.2% [72.7-85.4] | 13.9% | 41.0% [34.4-47.9] | 77.8% [72.5-83.1] | 93.1% [88.3-97.1] | 46.2% | 1.90% [1.55-2.24] / 1.44% | 1.46% [1.18-1.74] | 0.88% [0.70-1.07] | 8 / 12 / 17 | 12.3% | 94.6% |
| 80% under (a) | yes | 80.2% / 64.3% / 86.8%; 15.7 per day | 18.3 [15.6-20.8] | 79.5% [75.8-82.7] | 20.9% | 65.1% [61.2-68.9] | 10.3% | 30.2% [26.8-34.1] | 73.0% [69.5-76.3] | 87.3% [83.7-90.4] | 40.9% | 5.62% [4.89-6.28] / 4.26% | 4.41% [3.80-4.94] | 2.77% [2.37-3.11] | 6 / 11 / 16 | 13.3% | 92.5% |
| 70% under (a) | yes | 71.0% / 53.1% / 80.6%; 43.0 per day | 48.9 [44.1-53.1] | 73.1% [70.6-75.3] | 20.4% | 51.2% [48.9-53.4] | 9.8% | 20.0% [17.7-22.5] | 66.5% [64.0-69.2] | 82.0% [79.6-84.1] | 39.6% | 11.03% [10.16-11.84] / 8.37% | 9.06% [8.34-9.70] | 6.16% [5.67-6.58] | 4 / 9 / 15 | 14.7% | 88.6% |
| 50% under (a) | yes | 50.7% / 32.1% / 66.2%; 186.4 per day | 188.8 [174.2-201.1] | 52.6% [50.9-54.1] | 19.1% | 31.1% [29.8-32.4] | 8.5% | 9.0% [8.2-9.9] | 52.6% [51.1-54.1] | 67.7% [66.4-68.9] | 37.2% | 21.42% [19.95-22.67] / 16.25% | 18.86% [17.61-19.91] | 14.33% [13.48-15.05] | 0 / 7 / 14 | 24.4% | 78.9% |

## August, sealed: targets under (b), verifier head (b)

| target (set on November) | reached on November | November: (a) / (b) / (a or d); events | events per day, 8 districts | (a) any incident | chance (a) | (b) collision | chance (b) | (c) strict | (d) queue | (a) or (d) | chance (a or d) | collisions found: coverable / all logged | traffic-affecting found (coverable) | any incident found (coverable) | delay to the collision log, min (quartiles) | fired before the collision was logged | (a)-true events already in the log when fired |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 90% under (b) | **no** (highest kept) | 91.4% / 85.7% / 92.9%; 2.3 per day | 2.7 [2.1-3.3] | 88.1% [81.0-93.8] | 22.8% | 84.5% [77.4-90.5] | 13.7% | 47.6% [38.9-57.6] | 78.6% [71.2-85.9] | 91.7% [85.9-96.7] | 42.1% | 1.10% [0.82-1.38] / 0.84% | 0.81% [0.60-1.01] | 0.47% [0.35-0.59] | 11 / 15 / 19 | 8.5% | 97.3% |
| 80% under (b) | yes | 85.7% / 81.0% / 86.5%; 4.2 per day | 5.2 [4.2-6.3] | 88.3% [83.7-92.4] | 20.5% | 79.6% [73.2-85.3] | 11.0% | 38.9% [33.3-44.4] | 77.2% [71.8-82.7] | 93.2% [89.5-96.3] | 39.5% | 1.99% [1.60-2.40] / 1.51% | 1.51% [1.20-1.82] | 0.91% [0.72-1.12] | 9 / 13 / 18 | 7.0% | 93.0% |
| 70% under (b) | yes | 81.8% / 71.1% / 87.0%; 10.3 per day | 12.6 [10.5-14.8] | 85.4% [82.3-88.5] | 20.8% | 74.4% [70.7-78.4] | 11.1% | 35.5% [31.5-40.1] | 76.5% [73.0-80.1] | 90.0% [87.2-92.8] | 39.1% | 4.55% [3.86-5.19] / 3.45% | 3.50% [2.96-4.00] | 2.11% [1.77-2.44] | 8 / 13 / 16 | 9.6% | 94.0% |
| 50% under (b) | yes | 65.5% / 50.2% / 76.9%; 63.7 per day | 67.4 [61.1-73.0] | 68.2% [66.1-70.2] | 19.1% | 49.8% [47.6-51.5] | 8.9% | 17.8% [16.7-19.0] | 61.3% [59.2-63.3] | 78.2% [76.1-80.2] | 36.8% | 13.97% [12.82-15.03] / 10.60% | 11.38% [10.44-12.20] | 7.53% [6.90-8.08] | 3 / 9 / 15 | 16.3% | 85.7% |

## August, sealed: targets under (a or d), verifier head (a or d)

| target (set on November) | reached on November | November: (a) / (b) / (a or d); events | events per day, 8 districts | (a) any incident | chance (a) | (b) collision | chance (b) | (c) strict | (d) queue | (a) or (d) | chance (a or d) | collisions found: coverable / all logged | traffic-affecting found (coverable) | any incident found (coverable) | delay to the collision log, min (quartiles) | fired before the collision was logged | (a)-true events already in the log when fired |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 90% under (a or d) | yes | 64.8% / 53.9% / 90.5%; 10.1 per day | 11.4 [9.6-13.2] | 62.3% [57.7-66.4] | 21.6% | 49.9% [47.0-53.2] | 10.2% | 14.2% [11.2-17.4] | 83.6% [79.1-87.4] | 91.5% [87.8-94.7] | 44.9% | 2.47% [2.08-2.87] / 1.88% | 2.01% [1.67-2.36] | 1.27% [1.03-1.50] | 6 / 15 / 22 | 16.5% | 80.9% |
| 80% under (a or d) | yes | 55.7% / 41.9% / 80.3%; 51.3 per day | 51.7 [45.2-57.5] | 60.7% [58.3-62.8] | 20.9% | 43.6% [41.3-45.8] | 10.1% | 13.6% [11.9-15.4] | 75.4% [72.9-77.8] | 85.3% [83.2-87.2] | 42.7% | 9.56% [8.55-10.44] / 7.25% | 7.92% [7.07-8.70] | 5.34% [4.74-5.88] | 2 / 11 / 17 | 20.2% | 82.5% |
| 70% under (a or d) | yes | 46.0% / 30.5% / 70.3%; 162.6 per day | 153.9 [137.2-168.5] | 50.5% [49.0-52.1] | 20.3% | 31.9% [30.2-33.5] | 9.4% | 8.8% [8.0-9.7] | 61.6% [59.9-63.4] | 74.4% [72.8-76.1] | 41.7% | 18.17% [16.79-19.41] / 13.79% | 15.43% [14.22-16.47] | 11.34% [10.52-12.04] | -2 / 8 / 15 | 26.8% | 75.6% |
| 50% under (a or d) | yes | 29.4% / 16.6% / 50.6%; 1012.6 per day | 992.5 [874.7-1107.4] | 30.3% [29.6-31.0] | 21.1% | 15.7% [15.3-16.2] | 9.9% | 2.9% [2.7-3.1] | 39.9% [39.2-40.6] | 52.1% [51.4-52.8] | 42.2% | 40.36% [37.70-42.64] / 30.62% | 37.12% [34.72-39.20] | 30.51% [28.54-32.22] | -23 / 1 / 11 | 47.2% | 55.6% |

## August, sealed: second variant (no clock or place inputs), same rule

| target (set on November) | reached on November | November: (a) / (b) / (a or d); events | events per day, 8 districts | (a) any incident | chance (a) | (b) collision | chance (b) | (c) strict | (d) queue | (a) or (d) | chance (a or d) | collisions found: coverable / all logged | traffic-affecting found (coverable) | any incident found (coverable) | delay to the collision log, min (quartiles) | fired before the collision was logged | (a)-true events already in the log when fired |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 90% under (a) | **no** (highest kept) | 85.7% / 78.6% / 86.7%; 3.3 per day | 4.2 [3.2-5.3] | 86.9% [80.5-92.4] | 21.4% | 77.7% [71.0-84.3] | 12.8% | 40.0% [33.6-47.2] | 75.4% [70.3-80.1] | 90.8% [85.7-95.6] | 43.1% | 1.57% [1.19-1.96] / 1.19% | 1.17% [0.88-1.47] | 0.70% [0.51-0.90] | 8 / 14 / 18 | 10.9% | 94.7% |
| 80% under (a) | yes | 80.0% / 69.1% / 84.5%; 7.3 per day | 9.4 [7.8-11.0] | 83.5% [79.2-87.5] | 20.7% | 70.1% [66.2-74.5] | 10.4% | 33.0% [28.5-38.2] | 70.4% [66.0-74.6] | 88.3% [85.2-91.7] | 40.7% | 3.08% [2.68-3.48] / 2.34% | 2.40% [2.09-2.69] | 1.47% [1.25-1.67] | 7 / 13 / 17 | 13.7% | 90.5% |
| 70% under (a) | yes | 70.3% / 54.3% / 80.1%; 39.4 per day | 46.2 [41.5-50.4] | 70.9% [68.4-73.1] | 19.9% | 50.7% [48.2-53.0] | 9.2% | 19.2% [17.5-20.9] | 65.3% [62.6-68.1] | 80.4% [78.0-82.6] | 38.5% | 10.19% [9.28-10.93] / 7.73% | 8.39% [7.62-9.04] | 5.68% [5.17-6.11] | 4 / 9 / 15 | 14.3% | 88.5% |
| 50% under (a) | yes | 50.2% / 32.3% / 66.0%; 177.7 per day | 189.6 [174.5-202.9] | 51.7% [50.0-53.0] | 18.4% | 30.6% [29.2-31.9] | 8.3% | 8.9% [8.1-9.7] | 51.9% [50.5-53.3] | 67.2% [65.9-68.4] | 36.4% | 21.11% [19.71-22.29] / 16.02% | 18.50% [17.37-19.45] | 13.98% [13.25-14.59] | 0 / 7 / 14 | 23.7% | 79.3% |
| 90% under (b) | **no** (highest kept) | 88.5% / 85.2% / 90.2%; 2.0 per day | 2.6 [2.2-3.2] | 84.1% [75.9-91.5] | 19.7% | 80.5% [72.4-88.5] | 10.4% | 42.7% [30.9-54.4] | 78.0% [70.6-85.1] | 91.5% [85.5-96.6] | 41.1% | 0.99% [0.77-1.22] / 0.75% | 0.73% [0.57-0.90] | 0.43% [0.33-0.52] | 12 / 16 / 21 | 10.6% | 97.1% |
| 80% under (b) | yes | 86.1% / 80.2% / 90.1%; 3.4 per day | 4.3 [3.5-5.0] | 85.0% [79.4-90.2] | 19.9% | 79.7% [74.5-85.2] | 9.5% | 41.4% [34.6-48.2] | 78.2% [71.7-83.9] | 91.0% [86.1-95.5] | 39.7% | 1.55% [1.29-1.80] / 1.18% | 1.14% [0.94-1.32] | 0.68% [0.55-0.79] | 12 / 15 / 19 | 6.6% | 94.7% |
| 70% under (b) | yes | 77.9% / 70.0% / 83.3%; 11.0 per day | 13.4 [11.5-15.2] | 81.7% [77.4-85.9] | 20.4% | 70.0% [65.6-74.5] | 10.7% | 31.5% [28.1-35.2] | 70.2% [65.4-74.4] | 86.8% [82.1-90.7] | 38.5% | 4.31% [3.78-4.81] / 3.27% | 3.36% [2.91-3.78] | 2.03% [1.76-2.30] | 8 / 13 / 17 | 10.0% | 92.9% |
| 50% under (b) | yes | 64.9% / 50.3% / 76.7%; 57.5 per day | 61.9 [56.2-67.0] | 67.2% [65.0-69.3] | 18.5% | 49.7% [47.5-51.8] | 8.5% | 16.6% [15.5-18.1] | 61.7% [59.5-64.0] | 78.5% [76.1-80.8] | 36.5% | 12.96% [11.95-13.85] / 9.83% | 10.56% [9.73-11.29] | 6.88% [6.37-7.31] | 4 / 10 / 16 | 15.5% | 87.1% |
| 90% under (a or d) | yes | 71.7% / 65.0% / 90.0%; 2.0 per day | 2.5 [1.9-3.1] | 66.7% [57.6-76.5] | 17.7% | 57.7% [48.7-67.4] | 8.3% | 15.4% [7.3-23.5] | 91.0% [85.2-95.9] | 97.4% [93.7-100.0] | 41.5% | 0.62% [0.43-0.79] / 0.47% | 0.50% [0.35-0.65] | 0.29% [0.20-0.37] | 11 / 22 / 25 | 8.9% | 84.6% |
| 80% under (a or d) | yes | 55.1% / 42.0% / 80.4%; 51.5 per day | 54.8 [47.9-61.2] | 58.1% [55.6-60.7] | 19.9% | 41.4% [38.9-44.1] | 9.6% | 12.0% [10.7-13.4] | 72.4% [69.8-75.0] | 83.2% [80.9-85.1] | 40.9% | 9.52% [8.55-10.42] / 7.22% | 7.82% [7.04-8.57] | 5.16% [4.64-5.64] | 3 / 11 / 17 | 18.6% | 80.2% |
| 70% under (a or d) | yes | 47.2% / 32.3% / 71.0%; 140.7 per day | 144.7 [129.3-158.6] | 49.8% [47.9-51.6] | 19.2% | 31.7% [29.9-33.5] | 9.0% | 9.1% [8.2-9.9] | 62.5% [60.6-64.4] | 74.1% [72.1-76.0] | 40.0% | 17.45% [15.93-18.69] / 13.24% | 14.82% [13.62-15.86] | 10.60% [9.81-11.26] | -2 / 8 / 15 | 26.2% | 76.5% |
| 50% under (a or d) | yes | 30.2% / 17.5% / 51.5%; 858.2 per day | 867.5 [760.8-975.7] | 30.3% [29.4-31.3] | 20.4% | 16.2% [15.6-16.8] | 9.7% | 3.1% [2.9-3.4] | 40.2% [39.5-41.0] | 52.1% [51.3-53.0] | 41.2% | 37.70% [34.94-40.11] / 28.60% | 34.31% [31.90-36.40] | 27.76% [25.80-29.39] | -21 / 1 / 12 | 45.1% | 57.0% |

## August, sealed: the first stage alone at its own November thresholds (the bar)

| target (set on November) | reached on November | November: (a) / (b) / (a or d); events | events per day, 8 districts | (a) any incident | chance (a) | (b) collision | chance (b) | (c) strict | (d) queue | (a) or (d) | chance (a or d) | collisions found: coverable / all logged | traffic-affecting found (coverable) | any incident found (coverable) | delay to the collision log, min (quartiles) | fired before the collision was logged | (a)-true events already in the log when fired |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 90% under (a) | **no** (highest kept) | 86.4% / 81.8% / 88.6%; 2.9 per day | 3.7 [3.0-4.5] | 75.0% [67.7-82.9] | 18.2% | 69.8% [61.7-79.3] | 10.1% | 42.2% [34.1-50.8] | 69.0% [62.0-75.5] | 84.5% [78.2-90.6] | 34.9% | 1.20% [0.95-1.47] / 0.91% | 0.88% [0.71-1.07] | 0.50% [0.40-0.60] | 12 / 15 / 18 | 9.9% | 95.4% |
| 80% under (a) | yes | 80.1% / 67.5% / 84.4%; 7.7 per day | 8.8 [7.7-9.9] | 76.6% [70.7-82.6] | 17.3% | 65.6% [59.7-72.3] | 8.4% | 38.1% [33.6-43.0] | 72.2% [67.0-77.2] | 86.4% [81.4-91.0] | 36.6% | 2.64% [2.28-3.04] / 2.00% | 2.00% [1.73-2.29] | 1.22% [1.07-1.38] | 9 / 14 / 18 | 10.1% | 90.9% |
| 70% under (a) | yes | 70.1% / 56.2% / 78.5%; 31.2 per day | 35.7 [32.6-38.6] | 67.5% [63.8-70.5] | 17.5% | 51.4% [48.5-54.2] | 7.7% | 26.7% [24.5-29.0] | 64.3% [61.3-67.2] | 76.9% [73.7-80.0] | 36.5% | 8.11% [7.38-8.81] / 6.15% | 6.46% [5.87-7.01] | 4.21% [3.85-4.56] | 5 / 10 / 17 | 13.9% | 90.1% |
| 50% under (a) | yes | 52.0% / 34.7% / 66.9%; 143.6 per day | 154.4 [141.8-165.3] | 50.8% [48.7-52.8] | 17.1% | 32.4% [30.6-34.0] | 7.6% | 12.6% [11.8-13.3] | 52.7% [51.2-54.1] | 66.3% [64.5-68.1] | 34.6% | 18.87% [17.65-19.86] / 14.31% | 16.05% [14.97-16.96] | 11.50% [10.84-12.04] | 1 / 8 / 15 | 21.4% | 80.4% |
| 90% under (b) | **no** (highest kept) | 86.2% / 83.8% / 88.8%; 2.7 per day | 3.3 [2.5-4.1] | 74.8% [67.4-82.3] | 18.8% | 69.9% [61.9-78.7] | 10.2% | 44.7% [35.9-53.8] | 71.8% [65.2-78.6] | 86.4% [79.8-92.6] | 35.4% | 1.08% [0.81-1.35] / 0.82% | 0.77% [0.59-0.96] | 0.44% [0.34-0.53] | 12 / 15 / 18 | 11.1% | 94.8% |
| 80% under (b) | yes | 86.4% / 81.8% / 88.6%; 2.9 per day | 3.7 [3.0-4.5] | 75.0% [67.7-82.9] | 18.2% | 69.8% [61.7-79.3] | 10.1% | 42.2% [34.1-50.8] | 69.0% [62.0-75.5] | 84.5% [78.2-90.6] | 34.9% | 1.20% [0.95-1.47] / 0.91% | 0.88% [0.71-1.07] | 0.50% [0.40-0.60] | 12 / 15 / 18 | 9.9% | 95.4% |
| 70% under (b) | yes | 83.5% / 70.9% / 88.0%; 5.3 per day | 6.0 [5.2-6.8] | 76.8% [70.3-83.5] | 17.0% | 68.1% [61.3-75.5] | 8.7% | 39.5% [34.2-44.9] | 71.4% [66.2-76.6] | 87.0% [81.7-92.2] | 35.8% | 1.85% [1.56-2.15] / 1.40% | 1.41% [1.18-1.63] | 0.82% [0.69-0.94] | 11 / 15 / 18 | 8.7% | 93.0% |
| 50% under (b) | yes | 66.3% / 51.1% / 76.1%; 44.5 per day | 50.8 [46.4-55.2] | 64.4% [61.4-67.1] | 17.7% | 46.9% [44.1-49.4] | 8.0% | 23.8% [21.8-25.8] | 61.6% [58.9-64.1] | 74.7% [71.9-77.1] | 36.2% | 10.26% [9.25-11.16] / 7.78% | 8.32% [7.54-9.02] | 5.47% [5.01-5.90] | 4 / 10 / 16 | 14.2% | 88.0% |
| 90% under (a or d) | **no** (highest kept) | 83.9% / 72.7% / 88.8%; 4.8 per day | 5.2 [4.4-6.0] | 77.6% [71.0-85.1] | 17.3% | 68.3% [60.6-76.6] | 9.2% | 41.6% [35.4-48.4] | 72.7% [67.3-78.4] | 87.6% [81.8-93.1] | 36.0% | 1.66% [1.38-1.96] / 1.26% | 1.28% [1.06-1.49] | 0.74% [0.62-0.85] | 10 / 14 / 18 | 10.0% | 93.6% |
| 80% under (a or d) | yes | 71.1% / 59.8% / 80.2%; 22.0 per day | 24.5 [22.3-26.9] | 69.1% [65.1-73.0] | 17.1% | 55.1% [51.3-58.7] | 7.6% | 29.7% [26.9-32.5] | 65.4% [62.6-68.5] | 78.6% [75.2-82.1] | 35.7% | 5.98% [5.39-6.59] / 4.53% | 4.72% [4.25-5.20] | 3.00% [2.71-3.28] | 7 / 11 / 17 | 11.0% | 91.6% |
| 70% under (a or d) | yes | 56.9% / 39.5% / 70.5%; 96.1 per day | 104.7 [96.2-111.9] | 56.1% [53.6-58.2] | 17.2% | 37.5% [35.5-39.5] | 7.8% | 16.8% [15.7-17.9] | 55.8% [54.2-57.4] | 69.4% [67.5-71.1] | 35.2% | 15.49% [14.36-16.43] / 11.75% | 13.03% [12.11-13.83] | 9.09% [8.51-9.60] | 2 / 9 / 16 | 18.5% | 84.4% |
| 50% under (a or d) | yes | 31.9% / 18.8% / 50.5%; 668.5 per day | 663.1 [595.7-728.5] | 32.1% [31.2-33.1] | 18.3% | 17.6% [16.9-18.2] | 8.5% | 4.5% [4.2-4.8] | 39.2% [38.3-40.1] | 50.9% [50.1-51.7] | 36.5% | 34.36% [32.14-36.32] / 26.07% | 31.16% [29.22-32.87] | 24.70% [23.20-25.99] | -14 / 4 / 13 | 38.5% | 63.4% |

## Precision at fixed found shares of coverable collisions (1% / 2% / 5% / 10%)

| | (a) | (b) | (a) or (d) |
|---|---|---|---|
| November, first stage | 86.3% / 80.2% / 71.1% / 62.6% | 81.7% / 67.7% / 59.9% / 46.3% | 88.6% / 84.7% / 80.2% / 73.9% |
| November, verifier head (a) (frozen) | 83.6% / 82.9% / 77.7% / 68.6% | 71.4% / 72.0% / 61.2% / 50.4% | 88.2% / 87.0% / 83.9% / 79.0% |
| November, verifier head (b) (frozen) | 89.3% / 81.7% / 76.6% / 67.5% | 84.1% / 76.0% / 64.8% / 52.7% | 92.3% / 86.2% / 84.0% / 78.3% |
| November, verifier head (a or d) (frozen) | 62.6% / 64.3% / 59.7% / 53.0% | 53.5% / 54.6% / 47.9% / 38.3% | 87.0% / 89.9% / 85.6% / 77.1% |
| August, first stage | 78.0% / 77.6% / 68.8% / 64.6% | 73.6% / 67.4% / 54.9% / 47.1% | 86.8% / 86.9% / 78.6% / 74.8% |
| August, verifier head (a) | 91.6% / 90.7% / 80.9% / 73.7% | 84.7% / 79.6% / 66.2% / 52.6% | 94.4% / 93.8% / 87.8% / 83.0% |
| August, verifier head (b) | 86.9% / 88.3% / 84.6% / 74.9% | 83.3% / 79.7% / 74.1% / 58.7% | 90.8% / 93.2% / 89.5% / 83.2% |
| August, verifier head (a or d) | 63.6% / 64.6% / 67.6% / 59.7% | 54.8% / 52.3% / 51.1% / 42.8% | 94.6% / 91.8% / 91.2% / 84.1% |

August, verifier minus first stage at 5% found (points, paired day-bootstrap): head (a) under (a) +12.2 [+7.8, +16.2]; head (b) under (b) +19.2 [+12.6, +23.1]; head (a or d) under (a or d) +12.6 [+8.5, +15.1]. At 2% found: +13.1 [+7.7, +19.9]; +12.3 [+5.7, +19.6]; +4.9 [+0.9, +9.5].

## What each technique added (November, precision at 5% of coverable collisions found, points)

| technique | compared with | (a) | (b) | kept |
|---|---|---|---|---|
| second-stage verifier, all inputs, 40 training days | first stage | +5.0 [+1.1, +9.3] | +4.3 [-0.9, +8.7] (head b) | yes |
| second-stage verifier without clock and place inputs, 40 days | first stage | +1.9 [-2.1, +5.9] | +1.3 [-3.5, +5.7] (head b) | second line |
| July added to the training rows (71 days instead of 40) | the same verifier on 40 days | +1.6 [-1.3, +4.4] | +0.6 [-3.1, +4.4] (head b) | yes (rule of addition 2) |
| **frozen verifier** (main variant, 71 days) | first stage | +6.6 [+2.9, +10.6] | +5.0 [-0.8, +10.2] (head b) | yes |
| hard-negative mining, round 1 (the highest-scored negatives added, 113,706 in all) | round 0 (a random tenth of the negatives) | -30.5 [-34.6, -26.6] | -27.5 [-31.8, -22.6] | no (rounds stopped) |
| round 0 of the mining (a random tenth of the negatives) | all negatives at once | -0.6 [-3.7, +2.5] | +0.2 [-3.4, +3.9] | no: all negatives kept |
| synthetic incidents (best of 3 variants: synthetic positives, weight 0.3) | verifier on real steps only | -0.1 [-2.3, +2.6] | +0.6 [-1.7, +3.4] | no |
| stopping policy (fitted Q iteration) | best simple rule (k = 2) on the same episodes | -0.7 [-2.7, +1.4] | -3.2 [-5.6, -0.7] | no |
| 2 steps in a row | 1 step, same episodes | +0.2 [-1.9, +2.2] | | no |
| 3 steps in a row | 1 step, same episodes | -2.4 [-4.9, -0.0] | | no |

Mining rounds (November): round 0 (56,853 negatives) (a) at 5% found 75.5%; round 1 (113,706 negatives) (a) at 5% found 45.0%; all 568,536 negatives at once 76.1%. Details: `verifier.md`.

Synthetic incidents: generator version 1: a classifier tells synthetic from real positive steps with AUC 0.999; generator version 2: a classifier tells synthetic from real positive steps with AUC 0.986. 902 of 8,000 drawn sites gave a positive candidate step. Details: `synth.md`.

Choice of the main variant (November, skill (a) = (precision - chance) / (1 - chance) at 5% found): all inputs 71.6%, without clock and place inputs 69.4%, first stage 64.6%. Main: **all sensor inputs**.

Learning curve (November, precision (a) at 5% found, verifier fitted on a part of the 40 days): all 40 days 76.1%; first 20 days 72.6%; last 20 days 76.0%; every other day (20 days) 73.2%. Half the days cost about 2 points, so July was added.

## How much is chance?

Chance = the same events against the log moved by whole weeks (place and clock kept). Skill = (precision - chance) / (1 - chance). `a_nc` etc. = the variant without clock and place inputs.

August (sealed):

| score | found share of coverable collisions | events per day | (a) | chance (a) | skill (a) | (b) | chance (b) | skill (b) | (c) strict | (a) or (d) | chance | skill |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| first stage | 2% | 6.6 | 77.2% | 17.8% | 72.3% | 67.0% | 8.9% | 63.7% | 39.2% | 86.8% | 36.6% | 79.2% |
| first stage | 5% | 20.0 | 69.2% | 17.4% | 62.7% | 55.3% | 8.0% | 51.4% | 31.2% | 78.7% | 35.8% | 66.9% |
| verifier head (a) | 2% | 4.8 | 90.3% | 23.8% | 87.3% | 79.5% | 13.6% | 76.3% | 41.9% | 93.4% | 45.8% | 87.9% |
| verifier head (a) | 5% | 16.0 | 81.2% | 21.7% | 76.0% | 66.6% | 10.8% | 62.5% | 31.6% | 87.8% | 41.8% | 79.0% |
| verifier head (b) | 2% | 5.3 | 88.2% | 20.5% | 85.1% | 79.2% | 11.1% | 76.6% | 38.8% | 93.1% | 39.8% | 88.5% |
| verifier head (b) | 5% | 14.0 | 84.2% | 20.7% | 80.1% | 73.5% | 10.9% | 70.2% | 34.0% | 89.2% | 39.0% | 82.3% |
| verifier head (ad) | 2% | 9.1 | 64.0% | 21.3% | 54.2% | 51.4% | 10.5% | 45.7% | 15.1% | 91.8% | 45.0% | 85.0% |
| verifier head (ad) | 5% | 21.9 | 67.2% | 21.7% | 58.1% | 51.0% | 10.9% | 45.0% | 14.9% | 90.8% | 44.0% | 83.6% |
| verifier head (a_nc) | 2% | 5.6 | 84.5% | 21.8% | 80.1% | 74.9% | 12.2% | 71.4% | 38.3% | 89.3% | 42.7% | 81.3% |
| verifier head (a_nc) | 5% | 16.0 | 82.0% | 20.6% | 77.3% | 67.4% | 10.5% | 63.5% | 29.2% | 87.3% | 40.0% | 78.8% |
| verifier head (b_nc) | 2% | 5.8 | 85.1% | 20.8% | 81.1% | 77.3% | 10.8% | 74.6% | 35.8% | 91.4% | 39.5% | 85.8% |
| verifier head (b_nc) | 5% | 15.8 | 80.3% | 20.0% | 75.4% | 67.5% | 10.0% | 63.8% | 30.2% | 86.0% | 38.6% | 77.2% |
| verifier head (ad_nc) | 2% | 8.6 | 69.3% | 18.7% | 62.2% | 55.0% | 9.1% | 50.5% | 13.7% | 90.8% | 42.0% | 84.1% |
| verifier head (ad_nc) | 5% | 26.4 | 60.4% | 20.2% | 50.4% | 44.6% | 10.5% | 38.2% | 11.9% | 88.1% | 42.5% | 79.3% |

November (validation):

| score | found share of coverable collisions | events per day | (a) | chance (a) | skill (a) | (b) | chance (b) | skill (b) | (c) strict | (a) or (d) | chance | skill |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| first stage | 2% | 7.3 | 80.2% | 17.6% | 75.9% | 67.7% | 10.2% | 64.0% | 34.8% | 84.7% | 37.8% | 75.4% |
| first stage | 5% | 22.0 | 71.1% | 18.3% | 64.6% | 59.9% | 10.2% | 55.3% | 28.3% | 80.2% | 36.5% | 68.8% |
| verifier head (a) | 2% | 6.5 | 82.9% | 23.8% | 77.5% | 72.0% | 14.3% | 67.4% | 35.0% | 87.0% | 45.0% | 76.3% |
| verifier head (a) | 5% | 20.4 | 77.7% | 21.4% | 71.6% | 61.2% | 11.8% | 56.0% | 24.1% | 83.9% | 41.1% | 72.7% |
| verifier head (b) | 2% | 6.1 | 81.7% | 21.6% | 76.7% | 76.0% | 11.7% | 72.8% | 38.0% | 86.2% | 40.3% | 76.9% |
| verifier head (b) | 5% | 19.5 | 76.6% | 20.0% | 70.7% | 64.8% | 11.5% | 60.3% | 27.4% | 84.0% | 39.0% | 73.8% |
| verifier head (ad) | 2% | 9.1 | 64.3% | 23.5% | 53.4% | 54.6% | 11.6% | 48.7% | 12.3% | 89.9% | 46.2% | 81.2% |
| verifier head (ad) | 5% | 27.4 | 59.7% | 22.3% | 48.1% | 47.9% | 11.6% | 41.1% | 12.9% | 85.6% | 44.9% | 73.9% |
| verifier head (a_nc) | 2% | 6.5 | 80.9% | 19.9% | 76.1% | 70.5% | 12.1% | 66.4% | 34.0% | 84.7% | 41.4% | 73.9% |
| verifier head (a_nc) | 5% | 20.5 | 75.8% | 21.0% | 69.4% | 61.4% | 11.9% | 56.2% | 24.7% | 82.1% | 40.0% | 70.2% |
| verifier head (b_nc) | 2% | 6.4 | 80.6% | 19.6% | 75.9% | 74.3% | 10.7% | 71.2% | 37.3% | 86.1% | 40.1% | 76.7% |
| verifier head (b_nc) | 5% | 20.7 | 73.4% | 19.8% | 66.9% | 62.3% | 11.2% | 57.5% | 26.0% | 81.3% | 38.6% | 69.6% |
| verifier head (ad_nc) | 2% | 9.8 | 58.9% | 21.4% | 47.8% | 49.7% | 12.3% | 42.6% | 12.3% | 86.1% | 45.0% | 74.8% |
| verifier head (ad_nc) | 5% | 32.1 | 54.9% | 21.4% | 42.6% | 42.5% | 11.7% | 34.8% | 10.9% | 81.9% | 43.2% | 68.1% |

Log inputs (apart): adding 'minutes since the last incident logged nearby' gives precision (a) 100.0% / 100.0% / 100.0% / 100.0% at 1 / 2 / 5 / 10% found on November. This is a join of candidates with the log (an incident logged in the last 30 minutes satisfies (a) by definition), not a detection.

## What the remaining false events are

August, verifier head (a): the 200 highest-score events with no incident by (a) (taken at threshold 1.14, 914 events): 102 an incident on the route within 3 km, but 30-180 min before or 60-180 min after; 54 an incident on the route 3-10 km away; 3 an incident on another road within 3 km; 19 recurring slowdown at this clock; 22 none of these. 34% of them are matched by rule (d). List: `false_verifier_aug.md`.

November, first stage (step 2, `false_stage1.md`), same classes: 88 an incident on the route within 3 km, but 30-180 min before or 60-180 min after; 53 an incident on the route 3-10 km away; 6 an incident on another road within 3 km; 34 recurring slowdown at this clock; 1 holiday; 18 none of these; 31% matched by rule (d).

November, verifier head (a) (`false_verifier.md`): 88 an incident on the route within 3 km, but 30-180 min before or 60-180 min after; 45 an incident on the route 3-10 km away; 7 an incident on another road within 3 km; 1 closure, works or traffic control within 10 km; 34 recurring slowdown at this clock; 25 none of these; 30% matched by rule (d).

## Limits

- **One sealed month, one validation month.** Thresholds were set on November (rain, Thanksgiving) and applied to
  August (summer, no holiday), a month before the train span. Intervals are bootstrap over days inside the month;
  they do not cover month-to-month drift, which the gap between the November and the August columns shows.
- **90% is not established.** No setting reached 90% under (a) or (b) on November; the strictest setting of head
  (a) then measured 90% on August, with an interval from the mid-80s to the mid-90s. A threshold is the lowest one
  whose November precision met the target, which is a favourable pick; on August the 80% settings came out just
  under 80%.
- **Rule (a) is lenient where the log is dense.** The chance columns give the share of the same events that match
  the log of other weeks. The verifier with clock and place inputs raises chance precision a little: part of its
  gain is "fires where incidents are dense". The skill columns and the variant without those inputs show how much.
- **Most "false" events are real incidents matched too strictly**: the alarm is at the tail of the queue, 3-10 km
  upstream of the logged place or more than 30 minutes after the log. Rule (d) counts them; its own chance level is
  high (a 10 km by 3 hour window), so read the skill beside it.
- **The found shares are small at high precision.** The candidate steps themselves (first-stage score >= 1.0)
  cover under half of the coverable collisions; many logged collisions move no sensor. "Coverable" already
  leaves out collisions with no measuring sensor of the route within 3 km.
- **Truth is the dispatch log**: the logged minute is when the call was written, places are postmile estimates,
  and an unlogged slowdown counts as false.
- **Synthetic incidents are not realistic enough**: a classifier tells them from real collision steps almost
  perfectly even after the one fix (their falls are faster and their surroundings quieter); the plan allowed one fix.
- **Hard-negative mining** in the asked form (add the highest-scored non-incident steps) hurt: those steps are
  mostly real incidents outside the window, so the round teaches the model to reject what incidents look like.
  With all negatives in training there is nothing left to mine.
- **No per-lane data** in XTraffic: the lane-spread input could not be built.
- **First stage on the train span is cross-fitted** (two half-span boosters mapped to the frozen scale by
  quantiles); on July, August and November it is DetectorXT's frozen booster.
- The variant with log inputs is a join with the log, not a detector, and is not in the frozen pipeline.
- Live use differs: other year, other station set, live estimates flagged by PeMS, feed delay. Thresholds must be
  re-set on live candidates (`handover.md`).

## Files

`plan.md` (dated plan and additions), `sources.md`, `stage1.md` (step 1), `false_stage1.md` (step 2), `verifier.md`
(step 3), `synth.md` (step 4), `policy.md` (step 5), `frozen.json` / `frozen.md` (step 6), `chance_val.md`,
`chance_aug.md`, `false_verifier.md`, `false_verifier_aug.md`, `figure.png`, `verify.py`, `handover.md`, `model/`.
Scripts `00_sources.py` ... `12_handover.py`; shared code `pc.py`, `pe.py`, `pv.py`; `xtc.py` = DetectorXT's `common.py`.

Order of a rerun: `01_prepare.py` (tables, month 6 7 8, clean, profile, profile jul, alive) -> `02_stage1_scores.py` (fold, score
train, map, score aug, score jul) -> `05_features.py` (val, train, aug, jul) -> `03_stage1.py` -> `04_false.py stage1` ->
`06_verifier.py` -> `06b_learning_curve.py` -> `06d_nocontext.py` -> `06f_july.py fit` -> `06c_chance.py val` ->
`06e_choose.py` -> `06f_july.py oof` -> `07_synth.py` (gen 2, score; `05_features.py syn`; label, realism) ->
`07b_synth_eval.py` -> `08_policy.py` -> `09_freeze.py` -> `04_false.py verifier` -> `10_test.py open` (once) ->
`06c_chance.py aug` -> `11_report.py` -> `12_handover.py`.

