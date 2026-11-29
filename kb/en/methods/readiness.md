---
id: readiness
title: "Readiness"
description: "How Second Wind scores readiness for training from 0 to 100: five parts, their weights and a worked example."
summary: "Readiness 0–100 is a weighted average of last night's sleep (0.25), sleep over 3 nights (0.15), HRV against your range (0.25), the load ratio (0.2) and stress over 3 days (0.15). It is Second Wind's open estimate, not the watch's own value."
section: methods
order: 2
keywords: ["readiness", "training readiness", "ready to train"]
version: 1
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Garmin. Training Readiness (support article): the inputs Garmin lists."
  - "Plews DJ, Laursen PB, Stanley J, Kilding AE, Buchheit M. Training adaptation and heart rate variability in elite endurance athletes. Sports Med. 2013;43(9):773-781."
  - "Fullagar HHK, Skorski S, Duffield R, Hammes D, Coutts AJ, Meyer T. Sleep and athletic performance. Sports Med. 2015;45(2):161-186."
---
## What the bot shows

A score from 0 to 100 and a word for it: how ready the body is for a hard session today. Watch makers
usually calculate readiness with closed models and do not return it through their APIs, so the bot
calculates its own from the usual inputs, and always labels it "our estimate".

## How it is calculated

Each part gets a score from 0 to 100:

| Part | Score | Weight |
|---|---|---|
| Last night's sleep | the watch's sleep score as is | 0.25 |
| Sleep over 3 nights | average of the last 3 sleep scores | 0.15 |
| HRV | 100 inside your HRV range (the watch's baseline range); 85 above it; below it 100 − (low − value) ÷ low × 400, so 25% below the range gives 0 | 0.25 |
| Load | 100 up to a load ratio of 1.4, then falls in a straight line to 0 at 2.0 | 0.2 |
| Stress over 3 days | 100 − 2 × (3-day average stress from the watch − 25), not below 0; up to 25 counts as rest | 0.15 |

Readiness is the weighted average of the parts that have data; when a part is missing, the
weights of the rest are scaled up. With fewer than 3 parts the bot says there is too little data.

| Score | Word |
|---|---|
| 95 and above | excellent |
| 75–94 | high |
| 50–74 | moderate |
| 25–49 | low |
| below 25 | poor |

## Worked example

Sleep score 78, the average of three nights 72, HRV inside the range, load ratio 1.2, average
stress over three days 32:

- sleep 78 × 0.25 = 19.5;
- three nights 72 × 0.15 = 10.8;
- HRV 100 × 0.25 = 25;
- load 100 × 0.2 = 20;
- stress 100 − 2 × 7 = 86, × 0.15 = 12.9.

In total 88: **high**. If HRV had been 36 ms with the bottom of the range at 40, the HRV part
would be 100 − 4 ÷ 40 × 400 = 60, and readiness 78.

## Why it is built this way

- Sleep and HRV carry the most weight: they are the most direct signs of recovery that the watch
  measures every night.
- HRV falls steeply below the range: a drop of a quarter below your usual range is a strong signal
  on its own. Above the range is slightly lower than inside it, because an unusually high HRV can
  also come before an illness or after a very hard block.
- Load lowers readiness only after a sharp jump (above 1.4): a normal training week should not
  make every morning look bad.

## Limits

- Watch makers often also count recovery time from the last workouts. The bot shows its own recovery
  estimate next to readiness instead of mixing it in.
- The weights are a reasoned choice, not fitted to data; the score can differ from the watch by
  10–20 points, and that is expected.
- How you feel counts too. Low readiness with good feelings is a reason for an easier warm-up and
  attention, not a ban on training; high readiness with a sore throat is not a green light.
