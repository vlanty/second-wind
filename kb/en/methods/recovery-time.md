---
id: recovery-time
title: "Recovery time"
description: "How Second Wind estimates the hours until the next hard session from the per-workout load and this morning's sleep and HRV."
summary: "Each workout of the last 96 hours needs 6 + 0.2 × its load hours (at most 96); what is left of each is summed, and this morning's sleep and HRV adjust what is left from before the night. A rough, open stand-in for the closed recovery time of watch makers; the coefficients are starting values."
section: methods
order: 4
keywords: ["recovery time", "recovery hours", "how long to recover"]
version: 1
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Garmin. Recovery Time (support article)."
  - "Firstbeat Technologies. EPOC based training effect assessment. White paper, 2005."
  - "Bishop PA, Jones E, Woods AK. Recovery from training: a brief review. J Strength Cond Res. 2008;22(3):1015-1024."
---
## What the bot shows

A rough number of hours until the body is ready for the next hard session, for example "≈ 36 h".
Easy running or walking during that time is fine; the number is about the next quality workout
or race. Watch makers usually calculate recovery time with closed models and do not return
it through their APIs, so the bot calculates an open stand-in.

**The coefficients are starting values.** They will be tuned against the recovery time the watch
shows after real workouts.

## How it is calculated

1. **Each workout** of the last 96 hours needs 6 + 0.2 × load hours, at most 96. Workouts with
   a load below 10 (walks, stretching) need none.

   | Workout | Typical load | Hours needed |
   |---|---|---|
   | strength session | 30 | 12 |
   | easy run | 100 | 26 |
   | tempo run | 160 | 38 |
   | half marathon | 360 | 78 |

2. **What is left** of each (hours needed − hours since it ended) is summed, at most 96 hours.
3. **The latest morning** adjusts what is left from workouts done before that night (a workout
   done after waking up is counted as it is: the night says nothing about it):
   - sleep score below 60: +15%;
   - night HRV below your range: +20%;
   - when neither applies and sleep is 80 or more with HRV known: −10%.
4. **Rounded** on purpose: under 3 h "recovered"; below a day to the nearest 3 h; below two days
   to the nearest 6 h; above that in half days.

## Worked example

Yesterday's tempo run (load 160) ended 20 hours ago: 38 − 20 = 18 hours left. The long run two
days ago (load 250, needs 56 hours) ended 44 hours ago: 12 hours left. Together 30 hours. Sleep
score this morning 55: +15%, 34.5 hours, shown as **≈ 36 h**. An easy run today after waking up
would be added on top without the +15%.

## Why it is built this way

- A harder workout (higher EPOC) disturbs the body more and needs longer; a straight line is the
  simplest rule that keeps this order.
- Workouts close together add up: a tempo the day after a long run needs more rest than either on
  its own.
- Sleep and HRV in the morning show whether recovery went as expected. Poor sleep slows it, a good
  night with HRV in range speeds it up a little.
- The cap of 96 hours matches the four-day maximum common in watches.

## Limits

- It knows nothing about muscles: downhill running, a new shoe or strength work can leave
  soreness for days with a small load.
- The model sees the estimate together with the time it was made (refreshed after each sync), so
  it can account for the hours since.
- It is not a ban: feeling fresh earlier is fine for an easy session; feeling worse later is a
  reason to wait.
