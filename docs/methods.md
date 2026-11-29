# Methods

How Second Wind calculates everything it shows as **our estimate**. Garmin's own models
(Training Readiness, Training Status, Recovery Time, Performance Condition) are closed and the
Personal API does not return them. Garmin documents their inputs, so the bot uses transparent
rules over the same inputs. They are approximations, always labelled as Second Wind's, never
as Garmin values.

The code is the reference: `secondwind/core/estimates.py`, `secondwind/core/athlete.py`,
`terraform/modules/secondwind/sql/v_training_load_daily.sql`. When a number here changes, it
changes there too (a test checks the key values against this page).

- [Training load](#training-load)
- [Readiness](#readiness)
- [Training status](#training-status)
- [Recovery time](#recovery-time)
- [Heart-rate zones](#heart-rate-zones)
- [Personal norms](#personal-norms)
- [Nutrition](#nutrition)
- [Race time prediction and pace](#race-time-prediction-and-pace)
- [Period statistics](#period-statistics)
- [Performance condition: tried, not shown](#performance-condition-tried-not-shown)

## Training load

Per-workout load is Garmin's (`training_load`, based on EPOC); Second Wind only adds it up.

| Value | Calculation |
|---|---|
| Acute load | sum of the workouts' load over the last 7 days |
| Chronic load | average weekly load over the last 28 days (28-day sum ÷ 4) |
| Load ratio | acute ÷ chronic. Garmin's bands: below 0.8 low, 0.8–1.4 optimal, above 1.4 high. Not shown with less than 28 days of history |
| Load focus | 28-day split into low aerobic, high aerobic and anaerobic, from Garmin's training effect label |
| VO2 max trend | latest VO2 max and its change over 28 days |

## Readiness

A score from 0 to 100 from five parts, each scored 0–100:

| Part | Score | Weight |
|---|---|---|
| Last night's sleep | Garmin sleep score as is | 0.25 |
| Sleep over 3 nights | average of the last 3 sleep scores | 0.15 |
| HRV | 100 inside the personal normal range; 85 above it; below it 100 − (low − value) ÷ low × 400, so 25% below the range gives 0 | 0.25 |
| Load | 100 up to a load ratio of 1.4, then falls linearly to 0 at 2.0 | 0.2 |
| Stress over 3 days | 100 − 2 × (3-day average Garmin stress − 25), not below 0; up to 25 is rest | 0.15 |

Readiness = the weighted average of the parts that have data (weights renormalised). With fewer
than 3 parts the bot says there is too little data. Bands: 95 and above excellent, 75 high,
50 moderate, 25 low, below that poor.

Garmin also uses recovery time; Second Wind shows its own recovery estimate next to readiness
instead of mixing it in.

## Training status

Rules over the VO2 max trend (28 days), the load ratio and Garmin's HRV status, checked in this
order; the first that applies wins:

1. no workout for 7 days or more: **detraining**;
2. load ratio above 1.5: **overreaching**;
3. HRV status LOW, POOR or UNBALANCED with a load ratio of 0.8 or more: **strained**;
4. VO2 max up by 1 or more and the load ratio optimal: **productive**;
5. VO2 max down by 1 or more with a load ratio of 0.8 or more: **unproductive**;
6. load ratio low: **recovery**;
7. otherwise: **maintaining**.

Without 28 days of load history there is no status.

## Recovery time

A rough estimate of the hours until the next hard session, from Garmin's per-workout load.
Garmin's Recovery Time comes from a closed Firstbeat model; this is a transparent stand-in.
**The coefficients are starting values, to be tuned against the watch's own recovery time.**

1. Each workout of the last 96 h needs 6 + 0.2 × load hours, at most 96 h. Workouts with a
   load below 10 (walks, stretching) need none. Typical values from real data: an easy run
   (load about 100) about 26 h, a tempo run (about 160) about 38 h, a half marathon (about 360)
   about 78 h, a strength session (about 30) about 12 h.
2. What is left of each one (needed − hours since it ended) is summed, at most 96 h.
3. This morning adjusts it: sleep score below 60 +15%; night HRV below the normal range +20%;
   when neither applies and sleep is 80 or more with HRV known, −10%.
4. Shown roughly: under 3 h "recovered"; below a day to the nearest 3 h; below two days to the
   nearest 6 h; above that in half days.

The model sees the estimate with the time it was made (the data snapshot is refreshed after each
sync), so it can account for the hours since.

## Heart-rate zones

The zones are the watch's own, read from each new .FIT file (zone bounds, the method and the
threshold HR); Garmin keeps zones per sport and the bot prefers the running ones. Without zones
from the watch, in this order:

1. **Threshold HR** from `/profile` (Friel): zone bounds at 65%, 85%, 90%, 95% and 100% of the
   threshold, the top of zone 5 at max HR or 106% of the threshold.
2. **Karvonen** (% of heart-rate reserve) with resting HR from the profile or Garmin's 7-day
   average: bounds at resting + 50%, 60%, 70%, 80%, 90% and 100% of (max − resting).
3. **% of max HR**: 50%, 60%, 70%, 80%, 90%, 100%.

## Personal norms

The athlete's own normal range of resting heart rate, night HRV and sleep duration, in
`secondwind/core/baselines.py`. Garmin gives a normal range only for HRV; the bot shows both.

- **Window:** the last 28 days before today (today is what is compared), only days measured by
  the same source and method as the latest value (the method is stored with every value).
- **Norm:** the median of those days. **Range:** median ± 2.5 × the median absolute deviation, at
  least ±2 bpm, ±3 ms and ±30 min. On real data (166–168 days since June 2026) 15% of days fell
  outside for resting HR, 10% for HRV and 20% for sleep; with 2.0 instead of 2.5 sleep fell
  outside on 27% of days, too often to mean anything.
- **At least 14 days** are needed. After a change of watch (another source or method) the norm
  is rebuilt from the new days only, and the bot says how many of the 14 it has.

## Nutrition

General sports-nutrition guidance (the ACSM, Academy of Nutrition and Dietetics and Dietitians of
Canada position stand, 2016, and the IOC consensus), in `secondwind/core/nutrition.py`. Not an
individual diet or a medical prescription.

**Daily energy** (needs age, weight, height and sex in `/profile`; without them the bot asks for
them instead of guessing):

- resting energy, Mifflin–St Jeor: 10 × weight (kg) + 6.25 × height (cm) − 5 × age, +5 for men,
  −161 for women;
- × 1.2 for daily life without training;
- + the average training energy per day over the last 7 days, from the watch. Garmin's calories
  are rough for strength training and pilates.

**Carbohydrate per day**, by the average training time per day over the last 7 days: under 45 min
3–5 g/kg; 45 min to 1.5 h 5–7 g/kg; more 6–10 g/kg. **Protein** 1.2–2.0 g/kg.

**During exercise**, by duration: under 1 h no carbohydrate is needed; 1–2.5 h 30–60 g per hour;
over 2.5 h 60–90 g per hour, glucose and fructose mixed. Fluid 400–800 ml per hour, nearer the top
in heat; sodium 300–600 mg per hour.

The model sees the daily estimate in the athlete note, so answers with conditions ("what should I
eat before tomorrow's long run?") use the same numbers. The athlete's sex is also used for the
grammar of Russian answers; without it the answers stay neutral.

## Race time prediction and pace

- **Prediction:** Riegel's formula T2 = T1 × (D2 ÷ D1)^1.06, from the recent best effort (last
  365 days, Garmin's best splits) closest to the target distance.
- **Pace and time:** plain arithmetic: pace = time ÷ distance.

## Period statistics

Average, lowest and highest daily value of one metric (resting HR, HRV, sleep, steps, stress,
Body Battery) over the asked period, counting only days with data.

## Performance condition: tried, not shown

Garmin's Performance Condition (−20…+20) compares the first minutes of a run with the expected
effort. We tried an open version on 2026-11-28 with the per-second data (63 outdoor runs since
June 2026):

- the window from minute 6 to minute 20, flat seconds only (|grade| < 2%), speed above 1.6 m/s;
- efficiency = speed ÷ (heart rate − that morning's resting heart rate);
- score = the run's efficiency against the median of the previous 90 days (and, in a second
  version, against the speed expected at that heart rate from the same 90 days), clipped to ±20.

| Check | Against the median | Adjusted for intensity |
|---|---|---|
| Spread of the score | ±4.9 | ±5.1 |
| Correlation with that morning's HRV | −0.14 | 0.00 |
| with sleep score | −0.09 | 0.06 |
| with the load ratio the day before | +0.21 | +0.14 |
| between consecutive runs | 0.15 | 0.02 |

A real form signal would make runs two or three days apart alike; the scores were not, so they
reflected route, GPS, weather and wrist HR more than form. The bot therefore does not show it.
The long-term version of the same efficiency is useful and is in `/charts` (efficiency, m per
beat). Worth retrying with a chest strap and a fixed flat route.
