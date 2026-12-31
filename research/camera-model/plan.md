# Plan: a camera model that confirms freeway incidents

Written 2026-12-30, 13:31 Pacific (21:31 UTC), before any model was fitted and before the test span existed:
the test stills are the ones the collectors save **after** this file was written. What changed later is listed at the end.

## What exists today (counted before writing, no score)
- Stills: 335 monitored cameras (`mon` 126 since 29 Dec 18:11 Pacific, `mon2` 209 since 29 Dec 23:16), about 76,000 stills so far.
- Sensors: the live 5-minute files start at 08:45 Pacific on 30 Dec. The archive file of 29 Dec is not published yet
  (looked at 13:15 Pacific). So **every sensor label is from daytime of 30 Dec**; night stills have no sensor label
  unless the collection runs past sunset (about 16:50) or the 29 Dec file appears (then it is added to training only).
- District 4 (86 of the 335 cameras) stopped reporting measured values at about 10:25 Pacific (all stations at 0% observed).
  Its cameras have labels for 1.7 hours only.
- 197 cameras have a station within 1 km on their route that measured on at least half of today's steps.
- Collisions in view of a monitored camera (within 1 km and on the camera's route): 235 camera-collision pairs, 200 of them
  in the night before the sensors start; many of those precede the camera's first still (the cameras were chosen
  because of them) and will drop out.
- Collector sequences since the first quiet twin (08:00 Pacific): 174 collisions, about 600 twins so far.

## Splits (fixed here)
- **Cameras**: a camera is held out when `md5("cam<number>") mod 100 < 30` (`common.is_test_cam`): 94 of 335 monitored
  cameras, 44 of the 197 with a measuring station. The same rule applies to every Caltrans camera in the collector
  sequences. Held-out cameras are never used to fit anything (heads, scalers, PCA, thresholds, the usable-view head).
- **Time, stage A**: stills before 15:15 Pacific train, stills from 15:15 to 17:45 Pacific test.
- **Time, stages B and C**: anchors before 14:00 Pacific train, from 14:00 to 17:45 test (a longer test span, to get
  as many test collisions as the day allows). Stage A outputs that feed B and C come from a copy of the stage A
  model fitted only on stills before 14:00 ("early copy"), so nothing in B or C has seen their test span.
- **Headline** of every stage: held-out cameras in the test span. **Second number**: training cameras in the test span
  (seen cameras, later hours). Third, descriptive: held-out cameras in the training span (stage A only).
- The test span is scored once, by `a6_test.py` / `b2_test.py` / `c1_alarms.py`, after everything below is frozen in
  `frozen.json`. Model choices are made on the training span only, by cross-validation grouped by camera.

## Stills used (`a2_lists.py`; features are extracted once and cached)
- Every monitored camera: the first still of each 10-minute slot from 08:00 Pacific to the freeze.
- Plus, where the camera has a sensor value: the first still of each remaining 5-minute step when the label is
  congested or unclear (training span: more positives; this choice uses training labels only) and every step in the
  test span (no choice by label).
- Night before: 10-minute slots from 70 minutes before to 30 after each collision in view, and after twice as many
  calm anchors (seeded draw; no incident of any type within 3 km, 90 minutes either side).
- Collector sequences since the first twin: `now`, the stills 6, 12 and 20 minutes after, and two stored earlier
  stills (20 to 70 minutes old where the update interval allows). All collisions; 60% of the twins (by hash).

## Backbones (frozen on CPU; fine-tuning end to end is left to the GPU notebook)
- DINOv2 ViT-S/14 (Hugging Face `facebook/dinov2-small`, Apache-2.0, 88 MB) at 280 x 224: class token, mean patch
  token, 4 x 5 grid of pooled patch tokens.
- ResNet18 ImageNet (torchvision `IMAGENET1K_V1`, BSD-3-Clause, 45 MB) at 320 x 256: mean of the last block, 3 x 4 grid.
- Compared on stage A with the same heads. The better one on the camera-grouped cross-validation of the training
  span is used for stages B and C; both are shown on the test.

## Stage A: see traffic
- **Sensor value of a still**: over the mainline stations within 1 km on the camera's route that measure in that
  5-minute step (% observed 50 or more), both directions: lowest speed, lowest speed / usual speed (the live
  product's profile for that step).
- **Congested**: lowest speed under 35 mph or under 60% of usual. **Free**: lowest speed 50 mph or more and 80% of
  usual or more. In between: unclear, not used to fit or score the yes/no head. A second target, the lowest speed
  itself, is scored by rank correlation on all stills.
- **Pair** (got worse): a still against the same camera's stills 30 to 60 minutes earlier (mean of their features;
  one still is enough). Worse: lowest speed fell by 15 mph or more to under 45 mph. Not worse: it fell by less than
  5 mph. Else unclear. Inputs: features now, features before, their difference.
- **Heads**: (1) logistic regression on the standardised global feature; (2) a small network with attention pooling
  over the grid tokens (one hidden layer). Chosen by grouped cross-validation on the training span.
- **Usable view**: per camera. First by rule from image statistics: card or blank (white share), dark and flat,
  frozen (thumbnail repeats). Then a head fitted on training cameras: target = the camera's own out-of-fold
  agreement with its sensors in the training span (per-camera AUC of 0.75 or more = usable; cameras without
  4 congested and 4 free stills cannot be assessed and are left out); inputs = the camera's mean feature and image
  statistics. On the test: per-camera AUC of held-out cameras against the predicted usable score, and stage A on
  cameras predicted usable or not. Reported per camera in `cameras.csv`.
- **Baselines**: labels shuffled within the training set (same head); time of day only (hour, sun elevation);
  camera identity only (the camera's congested share in the training span; for held-out cameras this is not
  available and equals chance, shown as such, plus "route and district share" as the nearest substitute);
  image statistics only (brightness and so on, no backbone).
- **Measures**: AUC with a 95% interval from a bootstrap over cameras (1000 draws); precision at recall 0.5 and 0.8;
  day (sun above the horizon) and night apart; number of cameras and of congested stills in each cell.

## Stage B: confirm an incident
A unit is a sequence: one camera around one anchor time. Two constructions, never mixed inside one comparison:
- **B1, collector sequences**: collision (`data2`, within 500 m of the camera) against quiet twin (`data3`, same
  fetches; dropped when any incident was logged within 2 km from 60 minutes before to 30 after). After stills =
  `now` and +6, +12, +20; before stills = the stored earlier ones.
- **B2, monitor sequences** (the cameras' own streams): anchor = logged time of a collision within 1 km on the
  camera's route (no stored place: within 500 m). After stills: anchor to +25 minutes. Before stills: 60 to 15
  minutes before. Calm twins: anchors with no incident of any type within 3 km, 90 minutes either side. **Hard
  negatives**: anchors where the camera's sensors say congested and no incident was logged within 3 km and 90
  minutes. A sequence needs one after still and one before still that pass the image rules.
- **Inputs**: early-copy stage A outputs (congested: after mean and max, before mean; got worse; usable), the
  difference of the mean features after and before projected on 16 principal directions fitted on training
  sequences, its length relative to the spread among the before stills, thumbnail change, sun elevation.
- **Models**: logistic regression and gradient boosting (scikit-learn), chosen by grouped cross-validation on the
  training span. One model is fitted on B1 and B2 training sequences together with a flag for the construction.
- **Baselines**: shuffled labels; time of day only; camera identity only (seen cameras: the camera's training
  share of collisions; held-out: chance); stage A "congested" alone (does the confirmer add anything to "there
  is a queue"?).
- **Measures**: AUC (bootstrap over sequences grouped by camera), share of collisions flagged when 5%, 10%, 20% of
  twins are flagged, collisions against hard negatives apart, day and night apart.
- **Count rule** (kept from the first attempt): fewer than 30 test collisions in the headline cell means "not
  settled", whatever the numbers. The count is stated.

## Stage C: alarm AND camera
- Alarm events: the live product's alarms of today (`roadwatch/data/alarms.jsonl`), merged into events by the
  product's rule (same route and direction, 15 minutes, 2 miles). Second set: `../2026-crash-reports/alarms.jsonl`.
- Event with a camera: a monitored camera on the event's route within 2 km of its first station, with an after
  still (alarm time minus 5 to plus 15 minutes) and a before still. Camera score of the event = the highest stage B
  score among its cameras; also shown with stage A "congested" as the score.
- Truth, the product's rule: an incident on the same route within 3 km, logged from 30 minutes before to 60 after
  the alarm; "collision" or "any incident". Events younger than 60 minutes at the last log read are marked open.
- Thresholds are fixed on training-span events and twins (score quantiles), then applied to the test span
  (14:00 on). Reported: events kept and precision at each threshold, Wilson 95% intervals, held-out and seen
  cameras apart and together, the product's tiers apart when numbers allow.
- **90% rule**: "reached" needs precision of 90% or more at a pre-fixed threshold on at least 20 kept test events;
  "established" needs the lower end of the interval at 90% or more. Anything else is "not reached" or "not settled".
- **Reverse use**: for cameras with both a measuring station and an estimated station (% observed under 50) within
  1 km: does the camera's "congested" agree with the measured label better than the estimated station's own value
  does (AUC of each against the measured label, test span, held-out and seen cameras)?

## Changed after the plan was written (all before any test number; the test span was still being collected)
- 21:50 UTC. **Usable view target**: the camera's out-of-fold rank correlation between predicted and measured
  occupancy in the training span, instead of "per-camera AUC of 0.75 or more". Reason: only cameras that saw both
  congested and free traffic have an AUC, which leaves too few; occupancy varies on every camera. The head therefore
  has a third output (occupancy on a log scale). The head is a per-still ridge regression on the global feature and
  the image statistics; a camera is "usable" when its mean score is at or above the median training camera.
- 21:50 UTC. **Extra stage A variant**, reported beside the planned one, never replacing it: the logistic head with
  the camera's own baseline (inputs: feature, and feature minus the mean feature of that camera's stills before
  the cut; no label of the camera is used). It asks what a camera gains from knowing its own usual picture.
- 21:50 UTC. **Stages B and C always read DINOv2 features** (the sequence and night stills are embedded with DINOv2
  only, for CPU time), whichever backbone wins stage A.
- 21:50 UTC. **When the tests run**: 15 minutes after the freeze. Stage C leaves out alarm events younger than
  60 minutes at the last read of the incident log (their truth is not complete), so its test span ends about 16:55.
- 23:25 UTC. **Stage B candidates**: beside the difference of the frozen backbone feature, the difference of the
  hidden vector of the early stage A head (what stage A learned to read for traffic) is offered to the same
  logistic and boosting models; the cross-validation on training sequences picks one. This is the CPU form of
  "fine-tune from stage A"; the end-to-end form is in the notebook.
- 23:05 UTC. **One more stage A measure**, after the cross-validation of the training span showed it (pooled AUC by
  camera about 0.71, but a median AUC of about 0.9 inside single cameras): the AUC of the score among one camera's
  own stills (4 or more congested and 4 or more free in the cell), median over cameras. Reported beside the pooled
  AUC, which stays the headline. Centring the score on the camera's median was tried on the training span and did
  not raise the pooled AUC (0.68 against 0.71), so it is not used.
- 23:05 UTC. The notebook also tests the V-JEPA 2 video encoder (frozen, attentive probe, surprise) and a frozen
  DINOv2-B with the same probe, asked by the owner; CPU results below do not include them.
- 21:40 UTC. **GPU package** (asked by the owner through the main agent): `colab/dataset.zip` holds the stills of
  stages A and B and leaves this machine only if the owner uploads it. `colab/train.ipynb` fine-tunes end to end
  with the same splits. This replaces "never copied" below for that one file.
- Feature extraction ran at about 3 stills per second (the machine is shared), so the stage A set is the
  10-minute slots plus the congested and unclear 5-minute steps, as written above; nothing was dropped by label
  in the test span.

## Not done here
No faces, plates or people. Stills are read from the collectors' folders and never copied out of this machine by
this code; outputs are numbers. `examples.html` links to local files and is private.
