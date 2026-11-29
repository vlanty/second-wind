---
id: resting-hr
title: "Resting heart rate"
description: "What resting heart rate shows, how the watch measures it, why it goes up and down, and when it is about health rather than training."
summary: "Resting heart rate is the lowest stable heart rate of the day. 3–5 beats above your usual for a few days points to fatigue, poor sleep, stress or the start of an illness; a slow drop over months means better fitness."
section: recovery
bot_metric: resting_hr
keywords: ["resting heart rate", "resting hr", "rhr"]
version: 2
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Buchheit M. Monitoring training status with HR measures: do all roads lead to Rome? Front Physiol. 2014;5:73."
  - "Meeusen R, Duclos M, Foster C, et al. Prevention, diagnosis, and treatment of the overtraining syndrome: joint consensus statement of the ECSS and the ACSM. Med Sci Sports Exerc. 2013;45(1):186-205."
  - "Radin JM, Wineinger NE, Topol EJ, Steinhubl SR. Harnessing wearable device data to improve state-level real-time surveillance of influenza-like illness in the USA: a population-based study. Lancet Digit Health. 2020;2(2):e85-e93."
  - "Mishra T, Wang M, Metwally AA, et al. Pre-symptomatic detection of COVID-19 from smartwatch data. Nat Biomed Eng. 2020;4(12):1208-1220."
  - "Jensen MT, Suadicani P, Hein HO, Gyntelberg F. Elevated resting heart rate, physical fitness and all-cause mortality: a 16-year follow-up in the Copenhagen Male Study. Heart. 2013;99(12):882-887."
  - "Garmin. Resting Heart Rate (support article)."
---
## What it is

Resting heart rate is how fast the heart beats when the body needs almost nothing: lying still,
calm, digested, not cold or hot. It is the simplest sign of how hard the heart has to work to keep
you going, and it changes with fitness, recovery and health.

## How the watch measures it

The watch does not wait for you to lie still: it looks for the lowest stable stretch of the day,
usually during sleep. Garmin, for example, takes the lowest 30-minute average of the day. Other
makers use similar rules, so values from different watches can differ by a few beats: compare
values only from the same watch.

A morning measurement lying in bed gives slightly higher numbers than the night minimum, but
follows the same trend.

## Typical values

For adults at rest 60–100 beats per minute is the usual clinical range. Regular endurance training
lowers it: many recreational runners have 45–60, well-trained endurance athletes 40–50 and below.
A low rate in a fit person is normal as long as there is no dizziness, fainting or unusual
weakness.

As with HRV, the absolute number says little: 45 and 62 can both be healthy. What matters is the
change against your own norm.

## Why it changes

**Over months it goes down** with endurance training. The heart pumps more blood with each beat,
and the "rest" branch of the nervous system slows it more. A drop of 5–10 beats in the first months
of regular training is common.

**From day to day it goes up** with:

- fatigue after hard training days, especially several in a row;
- poor or short sleep;
- an illness starting: resting heart rate often rises a day or two before the first symptoms; in
  large studies of watch data this was enough to see flu waves and early infections;
- alcohol, a late heavy meal, dehydration, heat;
- psychological stress, travel, altitude;
- in many women, the second half of the menstrual cycle (by a few beats).

## How to read it

| What you see | What it usually means | What to do |
|---|---|---|
| Within your norm | recovery is normal | train as planned |
| 3–5 beats above for one day | yesterday's training, a late meal, alcohol, short sleep | usually nothing |
| 3–5 beats above for 2–3 days | fatigue is piling up, or an illness is coming | lower the intensity, sleep more |
| Higher together with HRV lower | a stronger signal of the same | easy days until both return |
| A sharp rise with fever, sore throat or unusual tiredness | illness | no hard training until well; with fever, rest |
| Slowly lower over months | fitness is growing | keep going |

One caution: in long, severe overtraining resting heart rate does not always go up, sometimes it
even goes down. That is why the bot reads it together with HRV, sleep, load and how you feel, not
on its own.

## How the bot uses it

- **[Personal norms](../../methods/personal-norms/):** your usual value and range over 28 days.
  A question like "what is my resting heart rate?" is answered with today's value against it, and
  the AI reviews and answers see it too.
- **`/charts`:** the trend over months.
- **Heart-rate zones:** Karvonen zones are calculated from resting heart rate when there are no
  zones from the watch, see [heart-rate zones](../../methods/hr-zones/).

## When it is about health

Over years, a lower resting heart rate goes together with lower cardiovascular risk, and regular
training is one of the few things that lowers it. See a doctor if your resting heart rate is
consistently above 100, if it is very low together with dizziness or fainting, or if the pulse
feels irregular. See also [warning symptoms](../red-flags/).
