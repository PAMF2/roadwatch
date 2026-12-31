# Camera model that confirms freeway incidents: results of 30 December 2026

Written by `r1_report.py` at 2026-12-31 02:13 UTC from the saved test outputs. Plan and rules: `plan.md` (dated before the test span existed). The test span was scored once per stage with the files named in `frozen.json`.

## Short answers

- **Stage A, can one still tell congested from free?** Held-out cameras, later hours: AUC **0.72** (95% 0.40-0.99) on 717 stills of 44 cameras, 65 congested stills on 5 cameras. Seen cameras, later hours: AUC 0.96 (0.94-0.98). No-skill on the headline cell: shuffled labels 0.39, time of day 0.54, camera or route share 0.72, image statistics 0.71.
- **Stage B, can stills before and after tell a logged collision from a calm moment?**
  - **held-out cameras, collector sequences (headline)**: 26 test collisions against 32 twins: AUC 0.72 (95% 0.58-0.84); time of day only 0.58, 'congested' alone 0.71, shuffled 0.50. **Fewer than 30 test collisions: not settled by the plan's rule.**
  - **seen cameras, collector sequences**: 59 test collisions against 76 twins: AUC 0.62 (95% 0.50-0.73); time of day only 0.69, 'congested' alone 0.74, shuffled 0.58. Count rule met (30 or more).
  - **held-out cameras, monitor sequences**: 7 test collisions against 260 twins: AUC 0.62 (95% 0.41-0.80); time of day only 0.37, 'congested' alone 0.56, shuffled 0.35. **Fewer than 30 test collisions: not settled by the plan's rule.**
  - **seen cameras, monitor sequences**: 26 test collisions against 635 twins: AUC 0.70 (95% 0.55-0.83); time of day only 0.48, 'congested' alone 0.74, shuffled 0.52. **Fewer than 30 test collisions: not settled by the plan's rule.**
- **Stage C, does 'alarm AND camera confirms' reach 90%?** **Not reached.** Sensor alarm events of the test span with a scored camera: 61; logged collision for 30%, any incident for 38%. No pre-fixed camera threshold gave 90% on 20 or more kept events; the table below shows every threshold.

## Data actually available

- Stills: 91971 on 335 monitored cameras (29 Dec 18:11 Pacific to 30 Dec 16:50, when the collection stopped; the planned freeze was 17:45). With a sensor value: 22768 on 268 cameras; congested 1477, free 19063, unclear 2228.
- Sensor labels exist only from 08:45 Pacific on 30 December (the live files). The archive file of 29 December was not published during the work, so the evening of 29 December has no label. **The collection stopped at about 16:50 Pacific, at sunset (low-consumption mode of the machine): the last still with a sensor value is from 16:44 Pacific. No labelled night still exists, in training or in the test.**
- District 4 (86 of 335 cameras) reported 0% observed on every station from about 10:25 Pacific: its cameras have labels for 1.7 hours of the morning only and are absent from the test.
- Cameras with a station within 1 km on the route that measured on half of the day's steps: 195 of 335; held out: 94 (44 with such a station).
- Features were extracted for 12732 stage A stills (26 removed by the image rule: card or blank).
- Backbones: DINOv2 ViT-S/14 (`facebook/dinov2-small`, Apache-2.0, 88 MB, Hugging Face) and ResNet18 (`IMAGENET1K_V1`, torchvision, BSD-3-Clause, 45 MB), both frozen on CPU. Chosen on the camera-grouped cross-validation of the training span: **dino** with head `att`.

## Stage A: congested or free from one still

Cross-validation on the training span (5 folds by camera), the basis of every choice:

| backbone / head | AUC (95%) | by fold |
|---|---|---|
| dino/lr0.01 | 0.73 (0.63-0.79) | 0.66 0.84 0.65 0.71 0.76 |
| dino/lr0.1 | 0.69 (0.59-0.76) | 0.58 0.83 0.62 0.69 0.70 |
| dino/lr1 | 0.67 (0.58-0.75) | 0.58 0.82 0.62 0.66 0.64 |
| dino/att | 0.76 (0.68-0.82) | 0.78 0.81 0.71 0.74 0.82 |
| res/lr0.01 | 0.69 (0.60-0.77) | 0.56 0.77 0.60 0.69 0.74 |
| res/lr0.1 | 0.67 (0.59-0.75) | 0.58 0.78 0.57 0.67 0.70 |
| res/lr1 | 0.66 (0.57-0.74) | 0.61 0.78 0.54 0.65 0.69 |
| res/att | 0.74 (0.65-0.80) | 0.61 0.80 0.69 0.75 0.78 |
| dino/camera_baseline_lr0.1 | 0.70 (0.61-0.76) | 0.64 0.82 0.66 0.65 0.70 |

Test (scored once). AUC with a 95% interval from a bootstrap over cameras; precision at recall 0.5 and 0.8 (threshold read on the same cell); base rate = share of congested stills.

| cell | light | backbone | stills | congested | cameras (with congestion) | AUC (95%) | precision at recall 0.5 / 0.8 | base rate | speed rank corr. |
|---|---|---|---|---|---|---|---|---|---|
| held-out cameras, test span (HEADLINE) | all | dino/att | 717 | 65 | 44 (5) | 0.72 (0.40-0.99) | 26% / 11% | 9% | 0.10 |
| held-out cameras, test span (HEADLINE) | all | res/att | 717 | 65 | 44 (5) | 0.71 (0.32-0.98) | 29% / 11% | 9% | 0.10 |
| held-out cameras, test span (HEADLINE) | all | extra: dino with the camera's own baseline | 717 | 65 | 44 (5) | 0.73 (0.28-0.98) | 37% / 10% | 9% | - |
| held-out cameras, test span (HEADLINE) | day | dino/att | 717 | 65 | 44 (5) | 0.72 (0.40-0.99) | 26% / 11% | 9% | 0.10 |
| held-out cameras, test span (HEADLINE) | day | res/att | 717 | 65 | 44 (5) | 0.71 (0.32-0.98) | 29% / 11% | 9% | 0.10 |
| held-out cameras, test span (HEADLINE) | day | extra: dino with the camera's own baseline | 717 | 65 | 44 (5) | 0.73 (0.28-0.98) | 37% / 10% | 9% | - |
| held-out cameras, test span (HEADLINE) | night | dino/att | 0 | 0 | 0 (0) | - (-) | - / - | - | - |
| held-out cameras, test span (HEADLINE) | night | res/att | 0 | 0 | 0 (0) | - (-) | - / - | - | - |
| held-out cameras, test span (HEADLINE) | night | extra: dino with the camera's own baseline | 0 | 0 | 0 (0) | - (-) | - / - | - | - |
| training cameras, test span (seen cameras) | all | dino/att | 2349 | 241 | 149 (24) | 0.96 (0.94-0.98) | 93% / 61% | 10% | 0.58 |
| training cameras, test span (seen cameras) | all | res/att | 2349 | 241 | 149 (24) | 0.95 (0.92-0.98) | 85% / 58% | 10% | 0.51 |
| training cameras, test span (seen cameras) | all | extra: dino with the camera's own baseline | 2349 | 241 | 149 (24) | 0.95 (0.92-0.97) | 76% / 53% | 10% | - |
| training cameras, test span (seen cameras) | day | dino/att | 2349 | 241 | 149 (24) | 0.96 (0.94-0.98) | 93% / 61% | 10% | 0.58 |
| training cameras, test span (seen cameras) | day | res/att | 2349 | 241 | 149 (24) | 0.95 (0.92-0.98) | 85% / 58% | 10% | 0.51 |
| training cameras, test span (seen cameras) | day | extra: dino with the camera's own baseline | 2349 | 241 | 149 (24) | 0.95 (0.92-0.97) | 76% / 53% | 10% | - |
| training cameras, test span (seen cameras) | night | dino/att | 0 | 0 | 0 (0) | - (-) | - / - | - | - |
| training cameras, test span (seen cameras) | night | res/att | 0 | 0 | 0 (0) | - (-) | - / - | - | - |
| training cameras, test span (seen cameras) | night | extra: dino with the camera's own baseline | 0 | 0 | 0 (0) | - (-) | - / - | - | - |
| held-out cameras, training span (descriptive) | all | dino/att | 1895 | 198 | 73 (17) | 0.73 (0.60-0.86) | 21% / 15% | 10% | 0.36 |
| held-out cameras, training span (descriptive) | all | res/att | 1895 | 198 | 73 (17) | 0.65 (0.49-0.81) | 18% / 13% | 10% | 0.27 |
| held-out cameras, training span (descriptive) | all | extra: dino with the camera's own baseline | 1895 | 198 | 73 (17) | 0.80 (0.70-0.89) | 33% / 23% | 10% | - |
| held-out cameras, training span (descriptive) | day | dino/att | 1895 | 198 | 73 (17) | 0.73 (0.60-0.86) | 21% / 15% | 10% | 0.36 |
| held-out cameras, training span (descriptive) | day | res/att | 1895 | 198 | 73 (17) | 0.65 (0.49-0.81) | 18% / 13% | 10% | 0.27 |
| held-out cameras, training span (descriptive) | day | extra: dino with the camera's own baseline | 1895 | 198 | 73 (17) | 0.80 (0.70-0.89) | 33% / 23% | 10% | - |
| held-out cameras, training span (descriptive) | night | dino/att | 0 | 0 | 0 (0) | - (-) | - / - | - | - |
| held-out cameras, training span (descriptive) | night | res/att | 0 | 0 | 0 (0) | - (-) | - / - | - | - |
| held-out cameras, training span (descriptive) | night | extra: dino with the camera's own baseline | 0 | 0 | 0 (0) | - (-) | - / - | - | - |

No-skill baselines and the thresholds fixed on the training span (chosen backbone):

| cell | light | model AUC | shuffled labels | time of day | image statistics | camera share (seen) or route share | strict threshold: precision / recall | loose threshold: precision / recall |
|---|---|---|---|---|---|---|---|---|
| held-out cameras, test span (HEADLINE) | all | 0.72 | 0.39 | 0.54 | 0.71 | 0.72 | 28% / 48% | 13% / 68% |
| held-out cameras, test span (HEADLINE) | day | 0.72 | 0.39 | 0.54 | 0.71 | 0.72 | 28% / 48% | 13% / 68% |
| held-out cameras, test span (HEADLINE) | night | - | - | - | - | - | - / - | - / - |
| training cameras, test span (seen cameras) | all | 0.96 | 0.53 | 0.53 | 0.66 | 0.92 | 40% / 93% | 22% / 100% |
| training cameras, test span (seen cameras) | day | 0.96 | 0.53 | 0.53 | 0.66 | 0.92 | 40% / 93% | 22% / 100% |
| training cameras, test span (seen cameras) | night | - | - | - | - | - | - / - | - / - |
| held-out cameras, training span (descriptive) | all | 0.73 | 0.42 | 0.66 | 0.64 | 0.73 | 27% / 42% | 16% / 75% |
| held-out cameras, training span (descriptive) | day | 0.73 | 0.42 | 0.66 | 0.64 | 0.73 | 27% / 42% | 16% / 75% |
| held-out cameras, training span (descriptive) | night | - | - | - | - | - | - / - | - / - |

Within one camera (added to the plan before the test, after the training span showed it): the AUC of the score among one camera's own stills, for cameras with 4 or more congested and 4 or more free stills in the cell. It asks whether the score moves with that camera's traffic, leaving aside that cameras differ in how they look.

| cell | cameras | median | quarter to three-quarter | mean | share of cameras above 0.7 |
|---|---|---|---|---|---|
| held-out cameras, test span | 2 | 0.54 | 0.40-0.69 | 0.54 | 50% |
| training cameras, test span | 2 | 0.89 | 0.83-0.94 | 0.89 | 100% |
| held-out cameras, training span | 10 | 0.89 | 0.64-0.98 | 0.80 | 70% |
| training cameras, training span (cross-fitted outputs) | 40 | 0.89 | 0.75-0.95 | 0.81 | 80% |

### Pair: did traffic get worse than 30 to 60 minutes before?

| cell | light | pairs | worse | cameras with a worse pair | AUC (95%) | plain difference of the congested score | precision at recall 0.5 | base rate |
|---|---|---|---|---|---|---|---|---|
| held-out cameras, test span (HEADLINE) | all | 714 | 8 | 2 | 0.59 (0.49-0.71) | 0.66 | 2% | 1% |
| held-out cameras, test span (HEADLINE) | day | 714 | 8 | 2 | 0.59 (0.49-0.71) | 0.66 | 2% | 1% |
| held-out cameras, test span (HEADLINE) | night | 0 | 0 | 0 | - (-) | - | - | - |
| training cameras, test span (seen cameras) | all | 2418 | 53 | 20 | 0.84 (0.75-0.91) | 0.81 | 11% | 2% |
| training cameras, test span (seen cameras) | day | 2418 | 53 | 20 | 0.84 (0.75-0.91) | 0.81 | 11% | 2% |
| training cameras, test span (seen cameras) | night | 0 | 0 | 0 | - (-) | - | - | - |
| held-out cameras, training span (descriptive) | all | 1706 | 109 | 21 | 0.71 (0.62-0.79) | 0.69 | 15% | 6% |
| held-out cameras, training span (descriptive) | day | 1706 | 109 | 21 | 0.71 (0.62-0.79) | 0.69 | 15% | 6% |
| held-out cameras, training span (descriptive) | night | 0 | 0 | 0 | - (-) | - | - | - |

Cross-validation of the pair head on the training span: `{"auc": 0.771, "lo": 0.729, "hi": 0.82, "n": 5494, "worse": 456, "auc_logit_difference": 0.754}`

### Usable view

Rule from pixels: card or blank stills are removed (count above). Head: per-still ridge on the feature and image statistics, target = how well the camera's stills tracked the sensors' occupancy in training (out-of-fold rank correlation). A camera is called usable when its mean score is at or above the median training camera (threshold 0.20). Per camera: `cameras.csv`.

| cameras | n | rank corr. of usable score with the measured relation (95%) | usable cameras | median measured relation: usable / other | stage A AUC: usable / other cameras (congested stills) |
|---|---|---|---|---|---|
| held-out cameras, test span | 44 | 0.05 (-0.29-0.38) | 16 | 0.20 / 0.07 | 0.79 (43) / 0.51 (22) |
| training cameras, test span | 151 | 0.30 (0.14-0.45) | 75 | 0.18 / 0.05 | 0.96 (220) / 0.91 (21) |
| held-out cameras, training span | 55 | 0.26 (-0.04-0.51) | 23 | 0.24 / 0.21 | 0.74 (95) / 0.72 (101) |
| training cameras, training span (cross-fitted outputs) | 158 | 0.81 (0.73-0.86) | 77 | 0.38 / 0.01 | 0.79 (470) / 0.66 (132) |

## Stage B: the incident confirmer

Sequences used in the test (construction, label, held-out camera): `{"('B1', 'collision', 0)": 59, "('B1', 'collision', 1)": 26, "('B1', 'twin', 0)": 76, "('B1', 'twin', 1)": 32, "('B2', 'collision', 0)": 26, "('B2', 'collision', 1)": 7, "('B2', 'hard', 0)": 37, "('B2', 'hard', 1)": 18, "('B2', 'twin', 0)": 635, "('B2', 'twin', 1)": 260}`. Model chosen on training sequences: `lr0.01/hid`. Training counts: `{"('B1', 'collision')": 81, "('B1', 'twin')": 186, "('B2', 'collision')": 63, "('B2', 'hard')": 43, "('B2', 'twin')": 1339}`.

Cross-validation on training sequences (5 folds by camera): lr0.01/emb: B1 0.54, B2 0.67, B2 against hard 0.66; lr0.1/emb: B1 0.53, B2 0.67, B2 against hard 0.63; lr1/emb: B1 0.52, B2 0.66, B2 against hard 0.62; gb0/emb: B1 0.47, B2 0.75, B2 against hard 0.82; lr0.01/hid: B1 0.58, B2 0.68, B2 against hard 0.64; lr0.1/hid: B1 0.56, B2 0.68, B2 against hard 0.63; lr1/hid: B1 0.55, B2 0.68, B2 against hard 0.61; gb0/hid: B1 0.46, B2 0.74, B2 against hard 0.77

B1 = collector sequences (collision within 500 m against quiet twin). B2 = the cameras' own streams (collision within 1 km on the camera's route against calm anchors; 'hard' = sensors congested, no incident logged within 3 km and 90 minutes).

| construction | cell | against | light | collisions | others | AUC (95%) | shuffled | time of day | camera identity | 'congested' alone | 'worse' alone | model minus 'congested' (95%) | collisions flagged at 10% / 20% of others | count rule |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B1 | held-out cameras, test span (HEADLINE) | twin | all | 26 | 32 | 0.72 (0.58-0.84) | 0.50 | 0.58 | 0.50 | 0.71 | 0.64 | -0.18-0.19 | 27% / 54% | **under 30: not settled** |
| B1 | held-out cameras, test span (HEADLINE) | twin | day | 26 | 32 | 0.72 (0.58-0.84) | 0.50 | 0.58 | 0.50 | 0.71 | 0.64 | -0.18-0.19 | 27% / 54% | **under 30: not settled** |
| B1 | training cameras, test span (seen cameras) | twin | all | 59 | 76 | 0.62 (0.50-0.73) | 0.58 | 0.69 | 0.48 | 0.74 | 0.74 | -0.22--0.01 | 17% / 34% | 30 or more |
| B1 | training cameras, test span (seen cameras) | twin | day | 57 | 76 | 0.63 (0.51-0.73) | 0.58 | 0.68 | 0.49 | 0.73 | 0.76 | -0.21-0.00 | 18% / 35% | 30 or more |
| B2 | held-out cameras, test span (HEADLINE) | twin | all | 7 | 260 | 0.62 (0.41-0.80) | 0.35 | 0.37 | 0.50 | 0.56 | 0.71 | -0.20-0.34 | 14% / 29% | **under 30: not settled** |
| B2 | held-out cameras, test span (HEADLINE) | twin | day | 7 | 260 | 0.62 (0.41-0.80) | 0.35 | 0.37 | 0.50 | 0.56 | 0.71 | -0.20-0.34 | 14% / 29% | **under 30: not settled** |
| B2 | held-out cameras, test span (HEADLINE) | hard | all | 7 | 18 | 0.41 (0.04-0.82) | 0.25 | 0.48 | 0.50 | 0.44 | 0.59 | -0.42-0.41 | 0% / 0% | **under 30: not settled** |
| B2 | held-out cameras, test span (HEADLINE) | hard | day | 7 | 18 | 0.41 (0.04-0.82) | 0.25 | 0.48 | 0.50 | 0.44 | 0.59 | -0.42-0.41 | 0% / 0% | **under 30: not settled** |
| B2 | training cameras, test span (seen cameras) | twin | all | 26 | 635 | 0.70 (0.55-0.83) | 0.52 | 0.48 | 0.68 | 0.74 | 0.74 | -0.19-0.10 | 31% / 50% | **under 30: not settled** |
| B2 | training cameras, test span (seen cameras) | twin | day | 26 | 621 | 0.70 (0.57-0.82) | 0.53 | 0.49 | 0.68 | 0.74 | 0.74 | -0.18-0.10 | 31% / 50% | **under 30: not settled** |
| B2 | training cameras, test span (seen cameras) | hard | all | 26 | 37 | 0.41 (0.21-0.62) | 0.46 | 0.61 | 0.56 | 0.40 | 0.49 | -0.20-0.20 | 15% / 15% | **under 30: not settled** |
| B2 | training cameras, test span (seen cameras) | hard | day | 26 | 37 | 0.41 (0.21-0.62) | 0.46 | 0.61 | 0.56 | 0.40 | 0.49 | -0.20-0.20 | 15% / 15% | **under 30: not settled** |

## Stage C: sensor alarm AND camera confirms

Truth by the live product's rule: an incident on the same route within 3 km, logged from 30 minutes before to 60 after the alarm. Thresholds were fixed on the training span (the score that 50%, 80%, 90%, 95%, 98% of calm twins stay under). Intervals: Wilson 95%. Events younger than 60 minutes at the last read of the log are left out.

### Alarms of the live product (`roadwatch/data/alarms.jsonl`)

Events 1341, closed 1171, with a monitored camera on the route within 2 km 301, with a camera score 301.

- every alarm event of the train span, camera or not: 819 events, collision 18%, any incident 32%
- every alarm event of the test span, camera or not: 352 events, collision 26%, any incident 37%

**train | all cameras** (training span: thresholds come from here, descriptive only)

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 210 | 35 | 17% (12%-22%) | 62 | 30% (24%-36%) |
| confirmer score in the top 50% of calm twins | 148 | 23 | 16% (11%-22%) | 44 | 30% (23%-38%) |
| confirmer score in the top 20% of calm twins | 43 | 12 | 28% (17%-43%) | 20 | 47% (33%-61%) |
| confirmer score in the top 10% of calm twins | 18 | 7 | 39% (20%-61%) | 10 | 56% (34%-75%) |
| confirmer score in the top 5% of calm twins | 7 | 4 | 57% (25%-84%) | 5 | 71% (36%-92%) |
| confirmer score in the top 2% of calm twins | 4 | 3 | 75% (30%-95%) | 3 | 75% (30%-95%) |
| stage A congested, highest still above recall50 | 128 | 25 | 20% (14%-27%) | 44 | 34% (27%-43%) |
| stage A congested, highest still above recall80 | 193 | 32 | 17% (12%-22%) | 59 | 31% (25%-37%) |

**train | all cameras | tier month** (training span: thresholds come from here, descriptive only)

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 27 | 9 | 33% (19%-52%) | 14 | 52% (34%-69%) |
| confirmer score in the top 50% of calm twins | 23 | 6 | 26% (13%-46%) | 10 | 43% (26%-63%) |
| confirmer score in the top 20% of calm twins | 11 | 4 | 36% (15%-65%) | 6 | 55% (28%-79%) |
| confirmer score in the top 10% of calm twins | 8 | 3 | 38% (14%-69%) | 4 | 50% (22%-78%) |
| confirmer score in the top 5% of calm twins | 4 | 3 | 75% (30%-95%) | 3 | 75% (30%-95%) |
| confirmer score in the top 2% of calm twins | 3 | 2 | 67% (21%-94%) | 2 | 67% (21%-94%) |

**train | all cameras | tier week** (training span: thresholds come from here, descriptive only)

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 32 | 9 | 28% (16%-45%) | 12 | 38% (23%-55%) |
| confirmer score in the top 50% of calm twins | 24 | 6 | 25% (12%-45%) | 9 | 38% (21%-57%) |
| confirmer score in the top 20% of calm twins | 10 | 3 | 30% (11%-60%) | 5 | 50% (24%-76%) |
| confirmer score in the top 10% of calm twins | 5 | 3 | 60% (23%-88%) | 3 | 60% (23%-88%) |
| confirmer score in the top 5% of calm twins | 1 | 0 | 0% (0%-79%) | 0 | 0% (0%-79%) |
| confirmer score in the top 2% of calm twins | 0 | 0 | - (---) | 0 | - (---) |

**train | all cameras | tier day** (training span: thresholds come from here, descriptive only)

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 151 | 17 | 11% (7%-17%) | 36 | 24% (18%-31%) |
| confirmer score in the top 50% of calm twins | 101 | 11 | 11% (6%-18%) | 25 | 25% (17%-34%) |
| confirmer score in the top 20% of calm twins | 22 | 5 | 23% (10%-43%) | 9 | 41% (23%-61%) |
| confirmer score in the top 10% of calm twins | 5 | 1 | 20% (4%-62%) | 3 | 60% (23%-88%) |
| confirmer score in the top 5% of calm twins | 2 | 1 | 50% (9%-91%) | 2 | 100% (34%-100%) |
| confirmer score in the top 2% of calm twins | 1 | 1 | 100% (21%-100%) | 1 | 100% (21%-100%) |

**test | all cameras**

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 61 | 18 | 30% (20%-42%) | 23 | 38% (27%-50%) |
| confirmer score in the top 50% of calm twins | 54 | 14 | 26% (16%-39%) | 19 | 35% (24%-49%) |
| confirmer score in the top 20% of calm twins | 31 | 12 | 39% (24%-56%) | 14 | 45% (29%-62%) |
| confirmer score in the top 10% of calm twins | 20 | 9 | 45% (26%-66%) | 10 | 50% (30%-70%) |
| confirmer score in the top 5% of calm twins | 8 | 4 | 50% (22%-78%) | 4 | 50% (22%-78%) |
| confirmer score in the top 2% of calm twins | 5 | 3 | 60% (23%-88%) | 3 | 60% (23%-88%) |
| stage A congested, highest still above recall50 | 39 | 13 | 33% (21%-49%) | 15 | 38% (25%-54%) |
| stage A congested, highest still above recall80 | 51 | 17 | 33% (22%-47%) | 22 | 43% (31%-57%) |

**test | all cameras | tier month**

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 6 | 3 | 50% (19%-81%) | 4 | 67% (30%-90%) |
| confirmer score in the top 50% of calm twins | 5 | 2 | 40% (12%-77%) | 3 | 60% (23%-88%) |
| confirmer score in the top 20% of calm twins | 5 | 2 | 40% (12%-77%) | 3 | 60% (23%-88%) |
| confirmer score in the top 10% of calm twins | 3 | 2 | 67% (21%-94%) | 2 | 67% (21%-94%) |
| confirmer score in the top 5% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 2% of calm twins | 0 | 0 | - (---) | 0 | - (---) |

**test | all cameras | tier week**

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 9 | 4 | 44% (19%-73%) | 6 | 67% (35%-88%) |
| confirmer score in the top 50% of calm twins | 8 | 3 | 38% (14%-69%) | 5 | 62% (31%-86%) |
| confirmer score in the top 20% of calm twins | 5 | 3 | 60% (23%-88%) | 4 | 80% (38%-96%) |
| confirmer score in the top 10% of calm twins | 5 | 3 | 60% (23%-88%) | 4 | 80% (38%-96%) |
| confirmer score in the top 5% of calm twins | 3 | 2 | 67% (21%-94%) | 2 | 67% (21%-94%) |
| confirmer score in the top 2% of calm twins | 3 | 2 | 67% (21%-94%) | 2 | 67% (21%-94%) |

**test | all cameras | tier day**

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 46 | 11 | 24% (14%-38%) | 13 | 28% (17%-43%) |
| confirmer score in the top 50% of calm twins | 41 | 9 | 22% (12%-37%) | 11 | 27% (16%-42%) |
| confirmer score in the top 20% of calm twins | 21 | 7 | 33% (17%-55%) | 7 | 33% (17%-55%) |
| confirmer score in the top 10% of calm twins | 12 | 4 | 33% (14%-61%) | 4 | 33% (14%-61%) |
| confirmer score in the top 5% of calm twins | 5 | 2 | 40% (12%-77%) | 2 | 40% (12%-77%) |
| confirmer score in the top 2% of calm twins | 2 | 1 | 50% (9%-91%) | 1 | 50% (9%-91%) |

**test | held-out cameras**

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 20 | 7 | 35% (18%-57%) | 8 | 40% (22%-61%) |
| confirmer score in the top 50% of calm twins | 19 | 7 | 37% (19%-59%) | 8 | 42% (23%-64%) |
| confirmer score in the top 20% of calm twins | 9 | 6 | 67% (35%-88%) | 6 | 67% (35%-88%) |
| confirmer score in the top 10% of calm twins | 8 | 5 | 62% (31%-86%) | 5 | 62% (31%-86%) |
| confirmer score in the top 5% of calm twins | 4 | 3 | 75% (30%-95%) | 3 | 75% (30%-95%) |
| confirmer score in the top 2% of calm twins | 2 | 2 | 100% (34%-100%) | 2 | 100% (34%-100%) |
| stage A congested, highest still above recall50 | 10 | 6 | 60% (31%-83%) | 6 | 60% (31%-83%) |
| stage A congested, highest still above recall80 | 15 | 7 | 47% (25%-70%) | 8 | 53% (30%-75%) |

**test | seen cameras**

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 41 | 11 | 27% (16%-42%) | 15 | 37% (24%-52%) |
| confirmer score in the top 50% of calm twins | 35 | 7 | 20% (10%-36%) | 11 | 31% (19%-48%) |
| confirmer score in the top 20% of calm twins | 22 | 6 | 27% (13%-48%) | 8 | 36% (20%-57%) |
| confirmer score in the top 10% of calm twins | 12 | 4 | 33% (14%-61%) | 5 | 42% (19%-68%) |
| confirmer score in the top 5% of calm twins | 4 | 1 | 25% (5%-70%) | 1 | 25% (5%-70%) |
| confirmer score in the top 2% of calm twins | 3 | 1 | 33% (6%-79%) | 1 | 33% (6%-79%) |
| stage A congested, highest still above recall50 | 29 | 7 | 24% (12%-42%) | 9 | 31% (17%-49%) |
| stage A congested, highest still above recall80 | 36 | 10 | 28% (16%-44%) | 14 | 39% (25%-55%) |

- train span, ranking of alarm events by the camera score (n = 210): AUC for 'has a logged collision' 0.53 (0.40-0.69), for 'any incident' 0.57 (0.47-0.68); stage A 'congested' alone: 0.59 and 0.60.
- test span, ranking of alarm events by the camera score (n = 61): AUC for 'has a logged collision' 0.60 (0.37-0.75), for 'any incident' 0.58 (0.40-0.72); stage A 'congested' alone: 0.68 and 0.60.

### Second alarm set (`../2026-crash-reports/alarms.jsonl`, model `noD_040712`)

Events 385, closed 385, with a monitored camera on the route within 2 km 104, with a camera score 104.

- every alarm event of the train span, camera or not: 385 events, collision 22%, any incident 34%
- every alarm event of the test span, camera or not: 0 events, collision -, any incident -

**train | all cameras** (training span: thresholds come from here, descriptive only)

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 104 | 24 | 23% (16%-32%) | 36 | 35% (26%-44%) |
| confirmer score in the top 50% of calm twins | 80 | 16 | 20% (13%-30%) | 27 | 34% (24%-45%) |
| confirmer score in the top 20% of calm twins | 26 | 6 | 23% (11%-42%) | 11 | 42% (26%-61%) |
| confirmer score in the top 10% of calm twins | 8 | 3 | 38% (14%-69%) | 4 | 50% (22%-78%) |
| confirmer score in the top 5% of calm twins | 3 | 2 | 67% (21%-94%) | 2 | 67% (21%-94%) |
| confirmer score in the top 2% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| stage A congested, highest still above recall50 | 73 | 19 | 26% (17%-37%) | 28 | 38% (28%-50%) |
| stage A congested, highest still above recall80 | 100 | 23 | 23% (16%-32%) | 35 | 35% (26%-45%) |

**train | all cameras | tier month** (training span: thresholds come from here, descriptive only)

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 16 | 5 | 31% (14%-56%) | 9 | 56% (33%-77%) |
| confirmer score in the top 50% of calm twins | 14 | 4 | 29% (12%-55%) | 8 | 57% (33%-79%) |
| confirmer score in the top 20% of calm twins | 2 | 0 | 0% (0%-66%) | 1 | 50% (9%-91%) |
| confirmer score in the top 10% of calm twins | 1 | 0 | 0% (0%-79%) | 0 | 0% (0%-79%) |
| confirmer score in the top 5% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 2% of calm twins | 0 | 0 | - (---) | 0 | - (---) |

**train | all cameras | tier week** (training span: thresholds come from here, descriptive only)

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 18 | 7 | 39% (20%-61%) | 8 | 44% (25%-66%) |
| confirmer score in the top 50% of calm twins | 13 | 4 | 31% (13%-58%) | 5 | 38% (18%-64%) |
| confirmer score in the top 20% of calm twins | 8 | 3 | 38% (14%-69%) | 4 | 50% (22%-78%) |
| confirmer score in the top 10% of calm twins | 3 | 2 | 67% (21%-94%) | 2 | 67% (21%-94%) |
| confirmer score in the top 5% of calm twins | 2 | 2 | 100% (34%-100%) | 2 | 100% (34%-100%) |
| confirmer score in the top 2% of calm twins | 0 | 0 | - (---) | 0 | - (---) |

**train | all cameras | tier day** (training span: thresholds come from here, descriptive only)

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 70 | 12 | 17% (10%-28%) | 19 | 27% (18%-39%) |
| confirmer score in the top 50% of calm twins | 53 | 8 | 15% (8%-27%) | 14 | 26% (16%-40%) |
| confirmer score in the top 20% of calm twins | 16 | 3 | 19% (7%-43%) | 6 | 38% (18%-61%) |
| confirmer score in the top 10% of calm twins | 4 | 1 | 25% (5%-70%) | 2 | 50% (15%-85%) |
| confirmer score in the top 5% of calm twins | 1 | 0 | 0% (0%-79%) | 0 | 0% (0%-79%) |
| confirmer score in the top 2% of calm twins | 0 | 0 | - (---) | 0 | - (---) |

**test | all cameras**

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 50% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 20% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 10% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 5% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 2% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| stage A congested, highest still above recall50 | 0 | 0 | - (---) | 0 | - (---) |
| stage A congested, highest still above recall80 | 0 | 0 | - (---) | 0 | - (---) |

**test | held-out cameras**

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 50% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 20% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 10% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 5% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 2% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| stage A congested, highest still above recall50 | 0 | 0 | - (---) | 0 | - (---) |
| stage A congested, highest still above recall80 | 0 | 0 | - (---) | 0 | - (---) |

**test | seen cameras**

| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |
|---|---|---|---|---|---|
| alarm alone (camera in reach, scored) | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 50% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 20% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 10% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 5% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| confirmer score in the top 2% of calm twins | 0 | 0 | - (---) | 0 | - (---) |
| stage A congested, highest still above recall50 | 0 | 0 | - (---) | 0 | - (---) |
| stage A congested, highest still above recall80 | 0 | 0 | - (---) | 0 | - (---) |

- train span, ranking of alarm events by the camera score (n = 104): AUC for 'has a logged collision' 0.45 (0.28-0.62), for 'any incident' 0.51 (0.38-0.67); stage A 'congested' alone: 0.53 and 0.55.

**90% rule of the plan** (90% or more at a pre-fixed threshold on at least 20 kept test events; 'established' when the lower end of the interval is 90% or more): **not reached**.

## Reverse use: can the camera stand in for an estimated station?

Cameras whose stations within 1 km on the route are all estimates: 122 of 335 monitored; with no station at all within 1 km: 18. There is no truth at those places, so the check below uses cameras that have both a measuring and an estimated station within 1 km: truth = the measuring stations' label; compared = the camera's 'congested' and the estimated station's own value.

| cell | stills | congested | cameras | AUC camera (95%) | AUC estimated station (95%) | camera minus estimate (95%) | camera, loose threshold: precision / recall | estimated station rule: precision / recall |
|---|---|---|---|---|---|---|---|---|
| held-out cameras, test span | 406 | 60 | 24 | 0.72 (0.34-1.00) | 0.89 (0.66-1.00) | -0.44--0.00 | 19% / 70% | 100% / 15% |
| training cameras, test span | 1577 | 217 | 99 | 0.97 (0.93-0.99) | 0.89 (0.81-0.95) | 0.01-0.16 | 27% / 100% | 51% / 31% |
| held-out cameras, training span | 1125 | 165 | 48 | 0.64 (0.51-0.82) | 0.75 (0.56-0.94) | -0.29-0.10 | 19% / 71% | 95% / 22% |

## Reading of the numbers, in plain words

- **Stage A works on cameras it has seen and is unproven on new ones.** Later hours, seen cameras: AUC 0.96, well above the camera's own usual share (0.92), time of day (0.53) and image statistics (0.66). Held-out cameras: 0.72 with an interval from 0.40 to 0.99, because only 5 of the 44 held-out cameras had any congestion in the 95 minutes of test; image statistics (0.71) and the route's share (0.72) do as well there. On held-out cameras in the training span (17 with congestion) it was 0.73 (0.60 to 0.86).
- **The confirmer does not confirm collisions; it sees traffic.** Its AUC against calm twins (0.72 held-out, 0.62 and 0.70 seen) is matched or beaten by stage A's "congested" score alone (0.71, 0.74, 0.74), and against congestion without an incident it is at 0.41, chance or worse. The headline cell has 26 collisions, under the 30 of the count rule.
- **Stage C: the camera lifts precision a little and far from 90%.** 61 alarm events with a camera: 30% had a logged collision. The strictest thresholds reach 45% on 20 events and 60% on 5; all intervals overlap the 30%.
- **Reverse use**: a seen camera beats the estimated station (0.97 against 0.89); a new camera does not (0.72 against 0.89).
- **Usable view**: the head's score did not rank held-out cameras (rank correlation 0.05, interval -0.29 to 0.38). By the head, 16 of 44 held-out and 75 of 151 training cameras with sensors count as usable; stage A was better on those (0.79 against 0.51 on held-out cameras).
- The owner's expectation, "the camera can confirm if trained right", is **not supported by this day of stills with frozen backbones, and not refuted**: fine-tuning on a GPU, video, and more days are untested here.

## infer.py timing

Measured on this machine at 00:12 UTC while the feature extractor was using 3 threads beside it: one still, median 0.28 s per call; one still with a reference still, median 0.55 s (best 0.40 s); both computing only, picture already in memory. Loading the model once took 61 s here (48 s in an earlier run); most of that is importing torch on this loaded disk.

## What is not settled, said plainly

0. **The collection stopped early.** At about 16:50 Pacific (00:50 UTC) the machine went into a low-consumption mode asked by its owner: the camera monitors saved their last stills then and the last sensor file is 16:40 Pacific. The test span was planned to 17:45; it ends in fact at about 16:50 for stage A (95 minutes, 15:15 to 16:50) and for stages B and C (14:00 to 16:50, and less where an hour of log after the event is needed). **So there is no night test at all**: every number below is daylight. Feature extraction of the last stills and the tests themselves ran on one thread at idle priority.
1. **One day.** Every label is from 30 December 2026, 08:45 to 16:40 Pacific, a wet holiday-week Wednesday. Training saw mid-day traffic; the test is the afternoon peak of the same day. "Later hours" is a real split in time, but it is not another day: the same weather, the same roadworks, the same broken cameras.
2. **Night is untested and never trained.** The model saw no labelled night still (the 29 December sensor file was not published, and the collection stopped at sunset on the 30th). Night rows in the tables, where any appear, are a handful of stills around sunset. Stage B used night sequences of the evening of 29 December in training only.
3. **District 4 is missing from the test** (its stations reported 0% observed from 10:25). 86 of the 335 cameras, the Bay Area, contribute 1.7 morning hours to training and nothing to the test.
4. **The label is not what the camera sees.** "Congested" is the slowest measuring station within 1 km on the route, either direction. A camera turned the other way, zoomed on a ramp, or 900 m from the queue gets a label it cannot see. This caps every stage A number from above, by an amount this work cannot measure.
5. **Frozen backbones, sparse stills.** On this CPU (about 3 stills per second while the machine was shared) the backbones stayed frozen and the stills were thinned to one per 10 minutes (plus the 5-minute steps with a sensor value in the test span). End-to-end fine-tuning is in `colab/train.ipynb`; its results are not in this file.
6. **Collisions are few and mostly not in view.** A logged collision within 500 m or 1 km is often minor, on the other carriageway, or cleared before the next still. The logged time is the time of the call. A confirmer can only confirm what reaches the picture.
7. **Stage C runs on a selected set.** The 335 cameras were chosen because collisions were logged near them the night before; an alarm event enters stage C only if one of them is on its route within 2 km. Truth is the highway patrol log, which misses queues nobody phoned in. Several thresholds are shown; the intervals are per threshold, with no correction for looking at five of them.
8. **Thresholds of the confirmer** come from calm monitor twins of the training span (out-of-fold scores). They are not calibrated probabilities.
9. **Machine limits.** The contract asked for at most 3 threads. Feature extraction used 3; short test runs (the notebook's tiny check, fits) added 1 or 2 threads for some minutes at a time.

## What would improve it most (ranked by what today's numbers point to, not by tested gains)

1. **More days of the same collection** (cost: nothing, the collectors run). A week gives night and both peaks in training, a test on other days, and about 7 times the collisions: the stage B headline would pass the 30-collision rule every day and stage C would have hundreds of alarm events with a camera instead of tens. With the archive sensor files, every still of every day gets a label.
2. **Fine-tune the backbone on a GPU** (`colab/train.ipynb`, ready). The frozen features separate a camera's own busy and quiet stills (see "within one camera") but transfer weakly between cameras; that gap is what end-to-end training on thousands of sensor-labelled stills is for.
3. **Camera direction and carriageway.** Use the sensor direction that the camera's own stills follow best (per-camera fit over days), drop cameras that follow neither, and label by that direction only. Today's "usable view" head is a first step; a week of stills per camera would let it be measured per camera instead of predicted.
4. **Video instead of stills.** A queue is a matter of speed; one still shows density only. Five seconds of the HLS stream that many of these cameras publish (`streamingVideoURL`) per minute would give motion, stopped vehicles and flashing lights. This is also the input V-JEPA 2 was trained on; the notebook's V-JEPA test on stills minutes apart is not that.
5. **Denser stills around alarms.** When the sensor model raises an alarm, fetch that camera every minute for 20 minutes. It costs little and puts the stills where the question is.

