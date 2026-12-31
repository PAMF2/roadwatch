# Step 5: firing rule on a developing candidate (fitted on the train span, numbers on November)

Episodes: 210,651 on the train span, 146,783 in November. Delay cost 0.01 per minute.

| rule | (a) at 1% found | (a) at 2% found | (a) at 5% found | (a) at 10% found | (b) at 1% | (b) at 2% | (b) at 5% | (b) at 10% |
|---|---|---|---|---|---|---|---|---|
| score >= threshold for 1 step(s) in a row | 83.3% | 82.2% | 77.5% | 68.1% | 72.2% | 70.8% | 61.0% | 50.0% |
| score >= threshold for 2 step(s) in a row | 82.0% | 82.2% | 77.7% | 67.9% | 71.3% | 71.9% | 64.4% | 52.7% |
| score >= threshold for 3 step(s) in a row | 80.8% | 80.5% | 75.0% | 64.4% | 70.2% | 70.0% | 63.9% | 48.9% |
| plain threshold (no episodes) | 83.6% | 82.9% | 77.7% | 68.6% | 71.4% | 72.0% | 61.2% | 50.4% |
| policy (fitted Q, c swept) | 81.9% | 83.3% | 77.0% | 66.2% | 73.9% | 72.3% | 61.2% | 47.3% |

Policy minus the best simple rule (k = 2), precision (a) at 5% found: -0.7 points [-2.7, +1.4]; under (b): -3.2 points [-5.6, -0.7]. **Policy not kept**.
k = 2 minus k = 1: +0.2 points [-1.9, +2.2]; k = 3 minus k = 1: -2.4 points [-4.9, -0.0]; k = 1 on episodes minus the plain threshold: -0.2 points [-0.7, +0.4]. Rule kept: k = 1.

## Policy points

| c | events in November | precision (a) | collisions found (coverable) | mean wait, min |
|---|---|---|---|---|
| 8.00 | 8 | 75.0% | 0.1% | 8.0 |
| 6.43 | 70 | 81.4% | 0.7% | 10.6 |
| 5.16 | 193 | 83.4% | 1.9% | 10.2 |
| 4.15 | 375 | 80.5% | 3.6% | 9.9 |
| 3.33 | 528 | 78.0% | 4.5% | 9.2 |
| 2.68 | 929 | 74.0% | 6.6% | 7.8 |
| 2.15 | 1224 | 71.4% | 8.2% | 7.0 |
| 1.73 | 1740 | 66.3% | 9.9% | 5.6 |
| 1.39 | 2210 | 63.3% | 11.9% | 5.1 |
| 1.12 | 2707 | 60.4% | 13.2% | 4.7 |
| 0.90 | 3407 | 58.0% | 15.1% | 4.2 |
| 0.72 | 4588 | 53.6% | 17.4% | 3.5 |
| 0.58 | 6479 | 48.5% | 20.5% | 2.7 |
| 0.46 | 10940 | 41.3% | 25.9% | 1.6 |
| 0.37 | 20652 | 34.4% | 33.4% | 0.7 |
| 0.30 | 30455 | 30.5% | 38.8% | 0.3 |
