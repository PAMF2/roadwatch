# Handover: what the product can and cannot do with the camera

Read `results.md` first. Short version: **the test does not support using the camera to filter alarms or to raise
their stated precision.** 90% was not reached. This file describes only what the data does support, and how to run
the check live if the owner wants the camera to take part.

## Do not

- Do not drop alarms because the camera looks normal. The camera looked normal at 20 of the 27 alarms that had a logged collision.
- Do not print a higher precision for "camera confirmed" alarms. "Incident or congestion on camera" had 18% (9 to 34%)
  against 14% (10 to 20%) for the alarm alone. No gain is shown.
- Do not show any camera verdict at night. No alarm was tested at night; in 40 separate night cases the check could
  not judge 35% and gave the same answers for collisions and calm twins.

## What is supported

1. **Show the stills with the alarm.** The product already attaches up to 3 cameras to an event
   (`roadwatch/cameras.py`). A person looking at the page can see a queue or a clear road at once. That is the honest
   form of "the camera takes part" today.
2. **A rare badge "scene visible on camera".** In this test the call "incident visible" was made 4 times in 267 cases
   and every time a collision was logged (0 false in 200 cases without one). It fired on 1 of 27 alarm collisions.
   It may be shown as a badge on the event. It must not change the alarm's level, and the page must not state a rate
   for it until at least about 30 badged alarms have been checked against the log.

## How to run the check live

- When: once per event, when the event's lead alarm is raised, and once more 5 minutes later. Daylight only
  (07:30 to 16:30 Pacific clock in winter; better: skip when the still's mean brightness is low).
- Camera: nearest camera on the same route within 2 km of the lead station (what `Cameras.near` returns first).
  Skip cameras on a block list of cameras that do not show the road. Two such cameras turned up in 110 today
  ("I-15 : (88) 0.5 Miles S of Baseline", "TVC63 -- US-101 : AT COCHRANE RD IC").
- Stills: the current still, plus the reference still the Caltrans list already gives for the same camera
  (`referenceImage3UpdatesAgoURL` is 45 minutes back for cameras with a 15 minute reference rhythm). No own archive is needed.
  Skip the "Temporarily Unavailable" card (almost white picture, test in `common.live`).
  Do not store the stills; keep only the answers.
- Model call: one call to a vision model with the stills joined left to right in one picture (reference first), as in
  `blind.py`, and these fixed questions, answers from a closed list:
  - road visible and usable: ok / poor / dark / glare / away / no image
  - queue or stopped traffic in a direction: yes / no / cannot say
  - vehicle stopped on shoulder or in a lane: yes / no / cannot say
  - emergency lights or vehicles: yes / no / cannot say
  - debris or people on the road: yes / no / cannot say
  - traffic clearly worse than in the reference: yes / no / cannot say
  - final: incident visible / congestion only / normal / cannot tell.
    "Incident visible" only when the scene itself can be pointed at (emergency vehicle at a scene, lanes coned off,
    crashed vehicles with people). A lone car on the shoulder or a queue is not enough.
  - one sentence saying what is seen.
- The judge in this test was Claude, the model of this session, reading a 1298x260 sheet. Another model has not been
  tested; its answers would need the same blind check.
- Also record whether the camera view changed against the reference. Operators turned the camera to the scene in 3 of
  the 4 "incident visible" cases. Not tested as a rule.

## Cost per alarm (assumed, not measured)

- One sheet of four 320x260 stills is about 0.34 megapixel: about 450 image tokens, plus about 400 tokens of
  questions and about 120 tokens of answer. About 1,000 tokens per call, two calls per event.
- At assumed list prices of 1 to 3 dollars per million input tokens that is well under one cent per event.
  This morning the product's alarms made about 50 events per hour at week level or stricter and about 150 per hour at day level;
  about a quarter of events had a monitored camera in reach in this test (214 of 936), more if every Caltrans camera is used.
- Two image downloads per event from Caltrans (public URLs, same agent string as the collectors).

## Before believing any number from it

- Keep the same blind check running: store the model's answers at alarm time, match the patrol log an hour later, and
  count. This test had 27 collisions on one rainy morning. A precision claim needs several days and several hundred
  alarms with a camera, including clear weather and the evening peak.
- A better test of the camera than this one: measure the distance from camera to logged incident and look only at
  alarms where the camera is within about 500 m and pointed along the road. Today that was too few to count.
