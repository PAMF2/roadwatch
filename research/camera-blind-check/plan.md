# Camera confirmation test: plan, written before any still was judged (2026-12-30, about 13:20 Pacific)

## Question

When the sensor model raises an alarm, does a look at the nearest road camera tell real incidents from false alarms?
Does "sensor alarm AND camera confirms" reach 90% precision?

## The set (built by `build.py`, already run; counts known, no still opened yet)

- Group A, alarms: every alarm event of 2026-12-30, 09:35 to 13:05 Pacific. Alarm rows of four files are pooled
  (product `alarms.jsonl`, product `alarms_model_noD_040712.jsonl`, research `2026-crash-reports/alarms.jsonl`,
  research `2017-first-version/alarms.jsonl`) and merged into events by the product's rule (same route and
  direction, at most 15 minutes after the last alarm, 60 after the first, within 2 postmiles). 936 events.
  Kept: events with a monitored camera on the same route within 2 km of the event's lead station (214) and with all
  four stills of the nearest such camera (187 events, 110 cameras). All 187 are in daylight.
- Four stills per case: reference (nearest to 45 minutes before the alarm, within 30 to 60 minutes before), the still
  nearest the alarm time (within 5 minutes), and the stills nearest to 5 and to 10 minutes after.
- Group B, not chosen by a sensor: 40 collisions logged within 500 m of a camera (stills: 45 minutes before, when
  first seen, 6 and 12 minutes later) and, for each, a calm twin of the same camera: four of its stored earlier stills
  (135, 90, 75 and 60 minutes before), kept only when the patrol log has no incident within 3 km of the camera from
  30 minutes before to 60 after the twin time. 20 pairs by day and 20 by night (day = 07:30 to 16:30 Pacific clock),
  drawn at random with a fixed seed from 52 and 121 usable pairs. Group B is always reported apart from group A.
- The alarm group has no night case because the alarm files only start at 09:35 today. Night results come from
  group B only, and are therefore about "collision near a camera against calm", not about alarms.

## Labels (not from me; from the highway patrol log)

- `data2/incidents.jsonl`, road text from `places.jsonl`; route read from the road text by the product's rule.
- An event is "collision" when a collision or hit and run was logged on the same route within 3 km of the lead
  station from 30 minutes before to 60 minutes after the alarm; else "other incident" when any other entry was
  logged so; else "nothing". An incident whose road text names no state route cannot match.
- Labels are computed again when the key is opened, so that entries logged late are counted. Aggregate label counts
  of group A were printed at build time (26 / 19 / 142). I have not seen which case has which label.
- The log is not the truth: a real queue with no patrol entry counts as "nothing". A camera that shows congestion on
  a "nothing" case is counted as wrong here even when it may be right.

## Blind protocol

1. `blind.py` copies the stills of each case to random names in `blind/` and joins the four stills of a case into one
   sheet `blind/sNNN.jpg` (reference, at alarm, +5, +10, left to right, native size, no text about the case).
   Sheet numbers are a random order over both groups. 30 cases drawn at random appear twice under different numbers.
   The key (sheet -> case, still names) goes to `key.json`.
2. I do not open `key.json` or `cases.json` until every sheet has a saved judgment and the judgment file is hashed
   (`judgments.sha256`). The only thing I see when judging is the sheet.
3. The judge is the AI model running this session (Claude), reading each sheet as an image, in sheet-number order.
   No retries: the first answer stands. I do not use time stamps printed in the picture to guess the group.
4. Fixed questions per sheet, saved to `judgments.jsonl`:
   - `usable`: ok / poor (road visible but small, blurred, far) / dark (night, road not readable) / glare /
     away (camera pointed elsewhere, road not in view) / noimage (error card, frozen or broken picture)
   - `light`: day / night / dusk
   - `queue`: queue or stopped traffic in a direction, in any alarm still (y / n / ?)
   - `stopped`: vehicle stopped on the shoulder or in a lane (y / n / ?)
   - `emergency`: emergency lights or vehicles (y / n / ?)
   - `debris`: debris or people on the road (y / n / ?)
   - `change`: traffic clearly worse in the alarm stills than in the reference still (y / n / ?)
   - `call`: incident visible / congestion only / normal / cannot tell
     - incident visible = I can point at the incident itself: emergency vehicle or lights at a scene, crashed or
       stopped vehicles with people or responders, a blocked lane with traffic squeezing past, debris.
       A lone car on the shoulder is not enough.
     - congestion only = a queue or dense slow traffic, no incident scene in view.
     - normal = road readable, traffic flowing.
     - cannot tell = the road is not readable in the alarm stills.
5. Then `analyze.py` opens the key.

## Measures (fixed now)

- Group A, rule 1 "camera says incident visible", rule 2 "camera says incident visible or congestion only":
  number of alarm events kept, precision against collisions and against any incident, share of the labelled
  collisions / incidents kept. Precision with a Wilson 95% interval. Baseline: precision of all 187 alarms with no camera.
- The same by the event's strictest level (confirmed, month, week, day), as a description; these cells are small.
- Share of cases where the camera cannot tell (call = cannot tell), day and night apart.
- Group B: share of collision cases and of calm twins called incident / congestion, day and night apart.
- Consistency: on the 30 repeated cases, share with the same final call, and Cohen's kappa. For a repeated case the
  judgment of the lower sheet number is the one used in all other measures.
- "90% reached" means: the precision is 0.90 or more AND the lower end of its 95% interval is 0.90 or more.
  A point estimate of 0.90 on a handful of cases will be reported as "not shown".

## Known limits, stated before the result

- One morning of one day, daylight, about 3.5 hours. Mild-weather midday traffic.
- The camera can be up to 2 km from the station and the logged incident up to 3 km from the station, so the scene
  itself is often out of view; the camera then sees only the queue, or nothing.
- Stills are 320x260. One still every 2 to 5 minutes.
- Group B twins come from stills 15 minutes apart and collisions from stills 6 minutes apart. I cannot see that on the
  sheet except through a printed time stamp, which I do not use.
- One judge, one pass. The repeated cases measure my consistency, not my accuracy.
- Stills are private. Nothing leaves this machine. The demo page references local files only.
