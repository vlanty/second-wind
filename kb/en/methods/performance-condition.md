---
id: performance-condition
title: "Performance condition: tried, not shown"
description: "Why the bot does not show its own version of a ‘form today’ score such as Garmin's Performance Condition: the experiment on real runs and its results."
summary: "We tried an open ‘form today’ score, like Garmin's Performance Condition, on the project author's 63 runs: speed per heartbeat in the first minutes of a run against the last 90 days. The scores did not follow sleep, HRV or each other from run to run, so they reflected route, GPS and weather more than form, and the bot does not show them."
section: methods
order: 9
keywords: ["performance condition", "form today", "running efficiency"]
version: 1
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Garmin. Performance Condition (support article)."
  - "Firstbeat Technologies. Automated fitness level (VO2max) estimation with heart rate and speed data. White paper, 2014."
  - "Second Wind. Experiment on 63 outdoor runs, 2026-11-28 (this page)."
---
## What watches show

Some watches show a "form today" score in the first minutes of a run. Garmin's Performance
Condition, for example, is a number from −20 to +20 that the watch shows after 6–20 minutes of a
run: how today's effort compares with what your fitness predicts. +5 means you run more easily
than usual for that heart rate. The model is closed and the API does not return it.

## What we tried

An open version, checked on 2026-11-28 on the per-second data of the project author's 63 outdoor
runs since June 2026:

- the window from minute 6 to minute 20, only flat seconds (grade under 2%) and speed above
  1.6 m/s;
- efficiency = speed ÷ (heart rate − that morning's resting heart rate);
- score = the run's efficiency against the median of the previous 90 days, and in a second
  version against the speed expected at that heart rate from the same 90 days, clipped to ±20.

## What came out

| Check | Against the median | Adjusted for intensity |
|---|---|---|
| Spread of the score | ±4.9 | ±5.1 |
| Correlation with that morning's HRV | −0.14 | 0.00 |
| with sleep score | −0.09 | 0.06 |
| with the load ratio the day before | +0.21 | +0.14 |
| between consecutive runs | 0.15 | 0.02 |

A real form signal would be higher after good nights, lower after hard weeks, and alike for runs
two or three days apart. The scores did none of that: they followed route, GPS accuracy, weather
and wrist heart rate more than form. A number that looks precise but means little would mislead,
so the bot does not show it.

## What is shown instead

The long-term version of the same efficiency (metres per heartbeat, by week) is in `/charts`: over
months it does follow fitness. Worth retrying the daily score with a chest strap and a fixed flat
route.
