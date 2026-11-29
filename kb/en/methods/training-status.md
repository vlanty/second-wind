---
id: training-status
title: "Training status"
description: "How Second Wind names the direction of training (productive, maintaining, strained…) from the VO2 max trend, the load ratio and HRV."
summary: "Training status is a word for where training is heading: productive, maintaining, recovery, unproductive, strained, overreaching or detraining. Second Wind picks it by seven rules over the VO2 max trend for 28 days, the load ratio and the watch's HRV status; it needs 28 days of history."
section: methods
order: 3
keywords: ["training status", "productive", "unproductive", "overreaching", "detraining"]
version: 1
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Garmin. Training Status (support article): the levels and their inputs."
  - "Meeusen R, Duclos M, Foster C, et al. Prevention, diagnosis, and treatment of the overtraining syndrome: joint consensus statement of the ECSS and the ACSM. Med Sci Sports Exerc. 2013;45(1):186-205."
  - "Mujika I, Padilla S. Detraining: loss of training-induced physiological and performance adaptations. Sports Med. 2000;30(2):79-87."
---
## What the bot shows

One word with a short explanation: is the training making you fitter, holding the level, or
asking for more than the body can take. Watch makers' own training status is usually closed and not
available through their APIs; the bot uses three common inputs and simple rules.

## How it is calculated

Three inputs:

- **VO2 max trend:** the change of the watch's VO2 max estimate over 28 days;
- **load ratio:** acute (7 days) ÷ chronic (28 days) load, see [training load](../training-load/);
- **HRV status:** the watch's word for the last week of night HRV (balanced, unbalanced, low, poor).

The rules are checked in this order; the first that applies wins:

| # | Condition | Status |
|---|---|---|
| 1 | no workout for 7 days or more | **detraining** |
| 2 | load ratio above 1.5 | **overreaching** |
| 3 | HRV status low, poor or unbalanced with a load ratio of 0.8 or more | **strained** |
| 4 | VO2 max up by 1 or more and the load ratio 0.8–1.4 | **productive** |
| 5 | VO2 max down by 1 or more with a load ratio of 0.8 or more | **unproductive** |
| 6 | load ratio below 0.8 | **recovery** |
| 7 | otherwise | **maintaining** |

Without 28 days of load history there is no status.

## How to read it

- **Productive:** keep going; the load suits you.
- **Maintaining:** normal for most weeks. To grow, add a little volume or one more quality session,
  10% or so at a time.
- **Recovery:** fine for a planned easy week or a taper. If it lasts for weeks without a plan,
  the form fades.
- **Unproductive:** you train but VO2 max drops. Common causes: too little sleep, too much
  intensity, an illness coming, heat (VO2 max on the watch falls in heat), or simply estimate
  noise. Look at sleep and HRV first.
- **Strained:** recovery does not keep up. Take one or two easy days and see if HRV returns to
  the range.
- **Overreaching:** a week much harder than usual. Right after a race or a camp it is expected; as
  a habit it is the way to overtraining.
- **Detraining:** after a week without workouts. A short break costs little: noticeable aerobic
  losses start after two to four weeks.

## Order of the rules

Warnings come first on purpose: a jump in load or a strained recovery matters more than a VO2 max
rising at the same time. "Productive" needs both a rise of VO2 max and a load in the usual range,
so a single high estimate after a good race does not make the whole month productive.

## Limits

- The watch's VO2 max changes by whole units and depends on heat, terrain and the heart-rate
  sensor; a change by 1 is close to its noise.
- Some watches also show **peaking** (fitness at a high, load falling before a race); the bot does not
  show it.
- The status describes the last weeks, not your health. Persistent fatigue, a bad mood and falling
  results despite rest are reasons to see a doctor, whatever the status says.
