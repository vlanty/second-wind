---
id: body-battery-stress
title: "Body Battery and stress"
description: "What all-day stress and energy scores such as Garmin's Body Battery measure, how to read them and where they mislead."
summary: "Body Battery and stress are Garmin's own scores from heart rate variability. A low morning Body Battery or high resting stress for several days points to incomplete recovery; they do not compare across brands."
section: recovery
keywords: ["body battery", "stress", "stress level"]
version: 2
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Firstbeat Technologies. Stress and recovery analysis method based on 24-hour heart rate variability. White paper, 2014."
  - "Thayer JF, Åhs F, Fredrikson M, Sollers JJ, Wager TD. A meta-analysis of heart rate variability and neuroimaging studies: implications for heart rate variability as a marker of stress and health. Neurosci Biobehav Rev. 2012;36(2):747-756."
  - "Garmin. Body Battery and Stress Level (support articles)."
---
## What these scores are

Many watches turn heart rate and heart rate variability during the day into two simple scales: how
tense the body is right now and how much energy is left. On Garmin watches they are called
**stress** and **Body Battery**; other makers have similar scores under other names. They are
built on the same idea as [HRV](../hrv/): when the "rest" branch of the nervous system leads, the
heartbeat varies more and the body recovers; when the "fight or flight" branch leads, the rhythm
evens out and the body spends.

## Stress (0–100)

The watch analyses short stretches of heart rate and HRV while you are not moving much:

| Value | Meaning |
|---|---|
| 0–25 | rest |
| 26–50 | low stress |
| 51–75 | medium |
| 76–100 | high |

During workouts the stress score is not calculated: movement itself raises heart rate.

Important: for the watch all stress looks the same. A difficult conversation, a cold coming on,
heat, a big dinner, a glass of wine and the hours after a hard run all raise the score. It says
*that* the body is under load, not *why*.

## Body Battery (5–100)

A running balance of energy. It charges while you sleep and rest (low stress) and drains with
activity and stress. A typical day: it fills up overnight, drops with work and training, and
recovers a bit during calm breaks.

- **Morning value** is the most useful number: how well the night recharged you.
- **Charge overnight** tells more than the value itself: a night that adds only 20–30 points after
  a normal day is a weak recovery.

## How to read them

| What you see | What it usually means |
|---|---|
| Body Battery high in the morning after a normal day | good recovery |
| Low in the morning after a full night's sleep | incomplete recovery: hard training, alcohol, illness coming, stress |
| Stress high at rest for several days | fatigue, poor sleep, illness or worries; check HRV and resting heart rate |
| Stress high on one evening | a late meal, alcohol, a stressful day; usually nothing to do |
| Body Battery drains fast on a normal day | often the start of an illness or heat |

As with everything from the watch, look at patterns over several days and at what goes together:
a low Body Battery with low HRV and a higher resting heart rate is a clear signal; a low Body
Battery alone on a busy day is not.

## Limits

- These are the makers' own models: the scales of different brands cannot be compared, and after a
  change of watch the numbers mean something different.
- The watch needs to be worn at night and fairly snug; gaps in wear make the balance guess.
- Caffeine, a cold room or a full bladder can show as "stress" that has nothing to do with
  training.

## How the bot uses them

- **[Readiness](../../methods/readiness/):** the average stress of the last three days is 15% of
  the score: up to 25 counts as rest, every point above costs 2.
- **`/health` and answers to questions:** Body Battery and stress by day, read together with
  sleep, HRV and resting heart rate.
