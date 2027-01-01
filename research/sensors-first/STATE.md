# State of `sensors-first` (as left when the study ended)

Environment: `export PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1`, `python`, in this folder.
Reads only from `../2024-dispatch-log` (scores, series, log of 2024) and `../../data`, `../../model`
(2026); writes only here. No memory maps; peak memory about 1.5 GB; every step under 3 minutes.

**Finished 2027-01-01 00:12 (machine clock, UTC-4). Nothing is running.**

| step | state | files | redo |
|---|---|---|---|
| plan | written 2026-12-31 23:50 before any number; addition 1 at 23:56 (after November, before December); addition 2 after December | `plan.md` | |
| November run: 7 levels + grid of 135, choice of the operating level | done 23:54; ran twice, identical | `frozen_first.json`, `work/grid_nov.json`, `work/meas_nov.json` (`meas_nov_first_run.json` = first run, before the road rule was added) | `python 01_measure.py nov` (keeps `frozen_first.json`) |
| December run, everything frozen | done 23:59 | `work/meas_dec.json`, `work/al_<span>_<level>.npz` | `python 01_measure.py dec` |
| same event / never followed, 30 cases | done | `work/split_nov.json`, `work/split_dec.json`, `work/cases_dec.md`, `work/district_p95_nov.json` | `python 02_split.py nov; python 02_split.py dec` (nov first: it writes the district cut) |
| 2026 description | done 00:10 (the product keeps collecting; a rerun reads more log) | `work/live.json` | `python 03_live.py` |
| results | done | `results.md` (written by `04_report.py`; the 30 readings are typed in that script) | `python 04_report.py` |
| handover | done | `handover.md` | |

Not done, by decision (plan addition 1): scoring March-August 2024; the second detector of `local/pooled`.

Headline (December 2024, month level, 60 minutes, 800 m same route and direction): 100 silent alarms a day,
2.9% followed (2.3 to 3.4), other weeks 1.6%, equally slow and not flagged 2.0%. No level reaches one half;
the level frozen on November (12% there) gave 0 of 43 in December.

Checks made: event counts of the strict levels equal the earlier study's (857 / 200 / 155 / 105 in November) and
its "matched" counts are reproduced (164 and 145 of 200 at p80); every measured sensor-step of both months has a
score (no gap from the interrupted December scoring); the silence mask used for baseline B equals the
search-based silence on 200,000 random points; the November run gives identical numbers twice.
