# High-precision report of the frozen candidate (c_013)

Alarm event = alarms of neighbouring stations at most 15 minutes apart, merged. True = a recorded collision
(any road, with coordinates) within 3 km of a station of the event, event time from 30 minutes before to 60
minutes after the recorded time. Threshold and confirmation rule chosen on validation (22-30 Nov) for each
target precision; sealed days 1-14 Dec scored once with them. District 04.

Precision of chance (random measuring station-steps): validation 4.3%, sealed days 4.6%.

| target precision | rule | threshold | validation: precision (events, per day) | validation: share found | sealed: precision (interval by day) | sealed: events (true), per day | sealed: share found |
|---|---|---|---|---|---|---|---|
| 90.0% | not reached on validation with at least 20 events (best: 71.4%) | | | | | | |
| 80.0% | not reached on validation with at least 20 events (best: 71.4%) | | | | | | |
| 70.0% | 2 consecutive steps | 2.739 | 71.4% (21, 2.3 per day) | 5.7% | 77.0% (67.7% to 87.5%) | 61 (47), 4.4 per day | 7.2% of 705 |
| 50.0% | 2 consecutive steps | 1.911 | 51.0% (49, 5.4 per day) | 9.3% | 61.2% (55.6% to 66.7%) | 152 (93), 10.9 per day | 12.8% of 705 |

Share found = share of the in-range collisions of the main measure that have such an event (within 3 km,
event time from 30 min before to 60 min after the recorded time). Validation precision is optimistic: the
thresholds were chosen on it. About 20% of collisions are missing from the crash file, so some events
counted false are real; and in dense traffic a collision within 3 km and 90 minutes can be a coincidence
(see the precision of chance).
