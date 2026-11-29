---
id: hr-zones
title: "Heart-rate zones"
description: "Where the bot's heart-rate zones come from: the watch first, then the threshold heart rate, Karvonen or % of max HR."
summary: "The bot uses the zones from your watch, read from each new workout file. Without them it calculates zones from the threshold heart rate in /profile (Friel), from the heart-rate reserve (Karvonen) or from % of max heart rate, in that order, and says which."
section: methods
order: 5
keywords: ["heart rate zones", "hr zones", "karvonen", "threshold heart rate", "lthr"]
version: 1
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Karvonen MJ, Kentala E, Mustala O. The effects of training on heart rate; a longitudinal study. Ann Med Exp Biol Fenn. 1957;35(3):307-315."
  - "Friel J. The Triathlete's Training Bible. 4th ed. VeloPress; 2016."
  - "Tanaka H, Monahan KD, Seals DR. Age-predicted maximal heart rate revisited. J Am Coll Cardiol. 2001;37(1):153-156."
  - "Garmin. Heart Rate Zones (support article)."
---
## What the bot shows

Five zones with their heart-rate bounds and where they come from. The same zones are used for
time in zone, for the advice "keep it in zone 2", and in answers about workouts.

## Where the zones come from

**1. The watch.** Each new workout file (.FIT) carries the zones the watch used: their bounds, the
method (% of max, % of reserve or % of threshold) and the threshold heart rate. Many watches keep zones
per sport, and the bot prefers the running ones. The watch's own app calculates time in zone with
the same bounds, so the bot and the app agree.

Without zones from the watch, in this order:

**2. Threshold heart rate** from `/profile` (Joe Friel's running zones). Bounds at 65%, 85%, 90%,
95% and 100% of the threshold; the top of zone 5 is your max heart rate or 106% of the threshold.

**3. Karvonen, % of heart-rate reserve.** Reserve = max − resting heart rate. Bounds at resting +
50%, 60%, 70%, 80%, 90% and 100% of the reserve. Resting heart rate is from `/profile` or the watch's
7-day average.

**4. % of max heart rate:** 50%, 60%, 70%, 80%, 90%, 100%.

## Example

Max 185, resting 50, threshold 170:

| Zone | Threshold (Friel) | Karvonen | % of max |
|---|---|---|---|
| 1 | 110–144 | 118–131 | 92–111 |
| 2 | 144–153 | 131–144 | 111–130 |
| 3 | 153–162 | 144–158 | 130–148 |
| 4 | 162–170 | 158–172 | 148–166 |
| 5 | 170–185 | 172–185 | 166–185 |

The same person gets quite different zone 2 depending on the method: that is why the bot always
says which one it used.

## Which is better

- **Threshold** is the most precise, because it ties zones to what your body does at the boundary
  between steady and hard effort. Measure it with a 30-minute time trial (the average of the last
  20 minutes) or a lab test; the watch can also estimate it.
- **Karvonen** takes your fitness into account through resting heart rate and is fine without a
  threshold.
- **% of max** is the simplest and the roughest, especially when max heart rate is a formula
  (220 − age misses by 10 beats and more for many people). Better: the highest value you have seen
  at the end of a hard race or test.

## Limits

- Wrist heart rate lags in intervals and can lock onto cadence; a chest strap is more reliable.
- Heat, dehydration and fatigue raise heart rate at the same pace (cardiac drift), so in long or
  hot runs the zone rises without the effort changing.
