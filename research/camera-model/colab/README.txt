dataset.zip for colab/train.ipynb (camera model, GPU run). PRIVATE: holds road-camera stills that must not be published.

stills/<key>            the stills as collected (mon/<camera>/<unix>.jpg, mon2/..., data2/<n>.jpg, data3/<n>.jpg)
index.parquet           one row per still:
  key, path             path = stills/<key>
  k                     camera number (position in the Caltrans lists, as in the collectors)
  t                     unix seconds when the still was fetched
  source                mon, mon2 (monitor streams), data2 (collision sequences), data3 (quiet twins)
  heldout_camera        1 = held-out camera (md5 rule of plan.md), never used to fit
  span_A                stage A: train (before 15:15 Pacific), test (15:15 to 17:45), none (no sensor data at that time)
  span_B                stage B: train (before 14:00 Pacific), test
  A_set                 the still is in the CPU run's stage A set
  extra                 1 = ordinary training-span still with a sensor value that the CPU run did not embed
  vmin, rel, occmax     lowest speed (mph), lowest speed / usual, highest occupancy over the measuring mainline
                        stations within 1 km on the camera's route in that 5-minute step; nmeas = how many measured
  cong                  1 congested (vmin < 35 or rel < 0.6), 0 free (vmin >= 50 and rel >= 0.8), empty = unclear or no sensor
  sun                   sun elevation in degrees (day = above 0)
  min_since_collision   minutes since the nearest logged collision in view of the camera (-70..+30), else empty
  incident_3km_90min    any logged incident within 3 km and 90 minutes
sequences.parquet       stage B units: seq, cons (B1 collector / B2 monitor), label (collision / twin / hard),
                        k, t0 (anchor, unix), after and before (lists of keys), heldout_camera, span, sun
cameras.csv             district, route, direction, coordinates, stations nearby
constants.json          the cuts in unix seconds

Subsampling: monitor stills are the first of each 10-minute slot per camera since 08:00 Pacific, plus the first of
each 5-minute step where a sensor value exists (all of them in the test span). The night before is kept only around
collisions in view and around calm anchors. Quiet twins of the collectors: 60% (by hash).

Use: put the file at /content/dataset.zip (or let the notebook ask for it), run all cells, keep outputs.zip.
