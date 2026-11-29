---
id: training-load
title: "Training load and load ratio"
description: "How Second Wind adds up the watch's per-workout load into acute and chronic load, and what the ratio means."
summary: "Acute load is the sum of the last 7 days, chronic load the weekly average over 28 days, and their ratio shows how sharply training has grown: 0.8–1.4 is the usual range, above 1.5 the bot warns. The per-workout load itself comes from the watch."
section: methods
order: 1
keywords: ["training load", "acute load", "chronic load", "acwr", "load ratio"]
version: 1
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Firstbeat Technologies. EPOC based training effect assessment. White paper, 2005."
  - "Gabbett TJ. The training-injury prevention paradox: should athletes be training smarter and harder? Br J Sports Med. 2016;50(5):273-280."
  - "Impellizzeri FM, Tenan MS, Kempton T, Novak A, Coutts AJ. Acute:chronic workload ratio: conceptual issues and fundamental pitfalls. Int J Sports Physiol Perform. 2020;15(6):907-913."
  - "Garmin. Training Load and Acute Load (support articles)."
---
## What the bot shows

Training load is how much a workout disturbed the body. For each workout the watch estimates it
from heart rate as EPOC: how much extra oxygen the body needs after the effort to return to rest.
An easy hour is usually 60–120, a tempo run 130–200, a half marathon 300 and more. Second Wind
takes this number from the watch as is; it only adds the workouts up.

## How it is calculated

| Value | Calculation |
|---|---|
| Acute load | sum of the workouts' load over the last 7 days |
| Chronic load | average weekly load over the last 28 days (28-day sum ÷ 4) |
| Load ratio | acute ÷ chronic. The usual bands: below 0.8 low, 0.8–1.4 optimal, above 1.4 high. Not shown with less than 28 days of history |
| Load focus | 28-day split into low aerobic, high aerobic and anaerobic, from the watch's training effect label of each workout |
| VO2 max trend | latest VO2 max and its change over 28 days |

Example: in the last four weeks the workouts added up to 1,600, so chronic load is 400 a week.
This week has 520 so far: the ratio is 1.3, within the usual range. Another 200 in a race at the
weekend makes it 1.8, and the bot will say that the week was much harder than usual.

## How to read it

- **Below 0.8:** less than you are used to. Fine for a recovery week or a taper; for weeks on end
  the form slowly fades.
- **0.8–1.4:** training grows at a pace the body is used to.
- **Above 1.4–1.5:** a sharp jump. One such week after a race is normal; several in a row raise
  the risk of overload and injury, especially together with low HRV and poor sleep.

## Limits

- The idea of the ratio comes from team sports, where sudden jumps in load went together with
  more injuries. Later work showed that the ratio itself is a crude tool: it depends on how it is
  calculated and does not predict an injury for one person. The bot uses it only as a hint that
  the load has jumped, never as a forecast.
- The watch's own acute load uses weighted days, so it can differ from this plain sum by a few
  percent.
- Load from strength training and from workouts without a heart-rate sensor is underestimated.
- Load from different models is not mixed: every maker calculates it in its own way, so the bot adds
  up only load from one model (today, the EPOC-based load of Garmin watches).
