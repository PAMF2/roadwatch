# Handover: calling the camera model from the live product

For `../..` (read `roadwatch/cameras.py` first). Written 2026-12-30. Numbers and limits: `results.md`.
**Read "What the test says" at the end before wiring anything to an alert.**

## What it is
`infer.py` in this folder: one class, CPU only, no GPU.

```python
import sys; sys.path.insert(0, "../camera-model")
from infer import CameraModel
cam = CameraModel()                      # once per process: loads DINOv2 ViT-S/14 and the heads, about 1 GB of memory
out = cam.predict(url_now)                                           # one still
out = cam.predict(url_now, reference=url_before, stored_reference=True)   # with an earlier still of the same camera
```

`still` and `reference` may be an https address, a file path, bytes or a PIL image. Time per call (computing only,
3 threads): see the line "infer.py timing" in `results.md`; fetching the picture from Caltrans comes on top (0.2 to
1 s). Call it from a worker thread, never from the request path of the web server.

Files needed: `infer.py`, `backbones.py`, `lib.py`, `common.py`, `stagea.py`, `stageb.py`, `model/stageA_A.pt`,
`model/stageA_B.pt`, `model/stageB.pkl`, `weights/hf/` (DINOv2 ViT-S/14, `facebook/dinov2-small`, Apache-2.0, 88 MB).
Python 3.11, torch 2.x CPU, transformers, scikit-learn 1.9, numpy, pandas, pillow.

## Outputs
| key | meaning |
|---|---|
| `picture_ok` | False = "temporarily unavailable" card or blank frame. Ignore everything else. |
| `congested_score` | 0 to 1, higher = slow traffic in view. Not a probability. |
| `congested`, `congested_loose` | the score passes the strict / the loose threshold fixed on training data |
| `speed_mph` | rough estimate of the lowest speed nearby sensors would report |
| `usable_score`, `usable` | how well views like this one tracked the sensors in training; `usable` = at or above the median training camera |
| `worse_score` | with a reference: traffic got worse than at the reference (0 to 1) |
| `confirm_score`, `confirm_top20`, `confirm_top10`, `confirm_top5` | with a reference: the incident confirmer; the flags say the score is above what 80% / 90% / 95% of calm moments scored in training |
| `seconds` | computing time of the call |

## Where to call it in roadwatch
`Cameras.attach(events)` already gives each event up to 3 cameras on the route within 2 km (`url`, `km`,
`direction`, `update_min`). After it:

1. For each camera of a new event, `url_now = c["url"]`.
2. Reference still without storing anything: Caltrans keeps the previous pictures of every camera at
   `<folder>/previous/<name>-<n>.jpg` (n = 1..12 updates ago; the update interval is `referenceImageUpdateFrequency`
   in the camera list, 15 minutes for most). From `.../image/<name>/<name>.jpg` the address 30 to 45 minutes back is
   `.../image/<name>/previous/<name>-2.jpg` or `-3.jpg`. Pass `stored_reference=True`: this is the construction the
   confirmer saw in training as "B1". (If roadwatch ever keeps its own earlier still in memory, pass
   `stored_reference=False`.)
3. `out = cam.predict(url_now, reference=url_before, stored_reference=True)` for each camera; the event's camera
   score = the highest `confirm_score` among cameras with `picture_ok`.
4. Show it as an annotation on the event ("camera: queue in view / nothing unusual / no usable picture"), with the
   camera's `usable` flag. Do not drop or promote alarms on it (see below).

This changes one promise in `cameras.py`: today "roadwatch never downloads, stores, crops, enlarges or analyses a
picture". With this call the server downloads a still into memory, computes numbers and discards it; nothing is
written to disk. The project page and the docstring must say so before it is switched on. No faces, plates or
people are analysed: the model outputs traffic state only.

## Reverse use (where the sensors are only estimates)
`congested` / `congested_score` on a camera next to a station that does not measure: see the section "Reverse use"
of `results.md` for how it compares with the estimated station value before relying on it.

## What the test says (30 December 2026, daylight only, one afternoon; details in `results.md`)
- **Do not gate alarms on the camera.** On 61 alarm events of the test span with a monitored camera in reach, a
  logged collision followed 30% of them (any incident 38%). Keeping only those the confirmer scored in its top 10%
  left 20 events at 45% (interval 26% to 66%); top 2% left 5 events at 60%. 90% was not reached at any threshold.
- **The confirmer adds nothing to "the camera sees slow traffic".** Against calm moments it scored 0.72 (held-out
  cameras, 26 collisions) and 0.62 (seen cameras, 59 collisions); stage A's `congested_score` alone scored 0.71 and
  0.74. Against congestion with no incident logged it was at chance or below (0.41). So `confirm_score` is not
  worth showing yet; show `congested` and `worse_score`.
- **`congested_score` is good on a camera the model has seen, weak on a new one.** Later hours of the same day:
  AUC 0.96 on training cameras (precision 93% at half of the congested stills found), 0.72 on held-out cameras with
  an interval of 0.40 to 0.99 (only 5 held-out cameras had congestion), no better there than image brightness or
  the route's usual share. In practice: a camera needs its own labelled history (a day of stills next to a
  measuring station) before its score means much.
- **Where the station only estimates**: on seen cameras the camera agreed with the measuring stations better than
  the estimated station value did (AUC 0.97 against 0.89); on held-out cameras worse (0.72 against 0.89).
- **`usable`** is weak: its score did not rank held-out cameras by how well they followed the sensors (rank
  correlation 0.05), though stage A was better on the cameras it called usable (0.79 against 0.51).
- Night: never trained, never tested.

## Running the notebook on Kaggle instead of Colab
`colab/train.ipynb` starts from an empty machine. On Kaggle: upload `colab/dataset.zip` (1.15 GB) as a PRIVATE
dataset and attach it to the notebook; turn Internet ON (it downloads DINOv2-S and DINOv2-B, V-JEPA 2 ViT-L 1.3 GB
from Hugging Face and ResNet18 from torchvision); accelerator GPU T4. It finds `index.parquet` (or `dataset.zip`)
under `/kaggle/input`, reads the stills in place, writes only under `/kaggle/working` (`work/`, `outputs.zip`; take
the zip from the Output tab, there is no automatic download). Places can be forced with the environment variables
`DATA_DIR`, `DATASET_ZIP`, `WORK_DIR`, `OUTPUT_ZIP`. Checked here on CPU with a tiny subset through the default
path only; the Kaggle path itself was not run.

## Retraining
`python a1_pair.py; python a2_lists.py; python a3_extract.py` (features, resumable), `python a4_fitA.py A`,
`python a4_fitA.py B`, `python b1_build.py; python b2_fit.py`. The cuts and the freeze are constants in `common.py`
(today's values are for 30 December 2026); with more days, move them and keep whole days for the test.
GPU fine-tuning: `colab/train.ipynb` with `colab/dataset.zip` (private stills).
