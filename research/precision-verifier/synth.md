# Step 4: synthetic incidents (generated on 22 September - 31 October, tested on REAL November)

Sites drawn: 8,000 (uniform over stations and clock; night share 50%, rural 20%); with a queue at all (demand above the reduced capacity): 1,884; with at least one candidate step after the first stage: 1,224; with a positive step: 902. Synthetic candidate steps: 32,084, positive (within 3 km of the point, at most 30 min after onset) 10,384, exact negatives (queue tail or later) 21,700. Rejected draws: 16,513 with a logged incident near, 0 with candidate steps in the window, 139 without data.

## Realism: can a classifier tell synthetic positive steps from real strict-positive steps?

- generator version 1: out-of-fold AUC **0.999** (11,580 synthetic against 26,681 real rows; inputs without clock, place and usual level). Inputs that tell them apart most (median real / synthetic): `fall5_max_up1` 6.60 / 39.75, `ncand_cor24` 5.00 / 0.00, `fall5_max` 4.81 / 30.24, `v_p-2` 34.91 / 22.61, `dv_p-2` -13.62 / -40.69, `gb_mean12` 0.61 / -0.90, `v_p-1` 35.19 / 10.06, `gb1` 1.54 / 2.19.
- generator version 2: out-of-fold AUC **0.986** (6,017 synthetic against 24,068 real rows; inputs without clock, place and usual level). Inputs that tell them apart most (median real / synthetic): `fall5_max_up1` 6.60 / 27.78, `fall5_max` 4.81 / 19.47, `leff_ratio` 0.06 / 0.03, `gb_mean12` 0.61 / -0.70, `dv_p-2` -13.66 / -31.41, `fall5_max_dn1` 2.88 / 5.78, `gb5` 0.31 / -1.57, `qr_p+6` 0.92 / 0.92.

## Does it help on real November?

| stage | (a) at 1% found | (a) at 2% found | (a) at 5% found | (a) at 10% found | (b) at 1% | (b) at 2% | (b) at 5% | (b) at 10% | (a) at 5% minus reference [interval] | (b) at 5% minus reference |
|---|---|---|---|---|---|---|---|---|---|---|
| verifier, real only | 83.6% | 82.9% | 77.7% | 68.6% | 71.4% | 72.0% | 61.2% | 50.4% |  |  |
| real + synthetic positives (10,384 rows) | 82.6% | 81.2% | 74.3% | 67.0% | 73.6% | 71.2% | 58.7% | 48.7% | -3.4 [-5.8, -1.2] | -2.5 [-5.4, +0.5] |
| real + synthetic positives, weight 0.3 (10,384 rows) | 83.1% | 81.6% | 77.6% | 68.5% | 74.1% | 70.6% | 61.9% | 50.5% | -0.1 [-2.3, +2.6] | +0.6 [-1.7, +3.4] |
| real + synthetic positives + exact negatives (32,084 rows) | 84.2% | 83.3% | 76.6% | 68.4% | 73.1% | 71.3% | 59.4% | 50.0% | -1.1 [-3.0, +1.0] | -1.8 [-3.8, +1.2] |

Reference of the last two columns: the verifier fitted on real steps only.

Best variant: synthetic positives, weight 0.3; precision (a) at 5% found -0.10 points [-2.33, +2.58]. **Not kept: the interval does not exclude 0**.

## Rare kinds: step-level average precision by (a), real only against the best variant

| candidate steps of November | rows | share positive | real only | with synthetic | difference [interval] |
|---|---|---|---|---|---|
| night (22-06 h) | 18,865 | 29.5% | 0.509 | 0.508 | -0.0006 [-0.0107, +0.0099] |
| light traffic (usual flow under 100 veh / 5 min) | 2,680 | 28.2% | 0.415 | 0.411 | -0.0037 [-0.0122, +0.0046] |
| rural | 18,113 | 22.0% | 0.349 | 0.356 | +0.0074 [-0.0095, +0.0169] |
| all candidate steps | 598,069 | 30.2% | 0.459 | 0.458 | -0.0007 [-0.0021, +0.0006] |
