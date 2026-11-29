---
id: predictions
title: "Race predictions, pace and period statistics"
description: "How the bot predicts a race time with Riegel's formula, calculates pace and summarises a period."
summary: "A race time is predicted with Riegel's formula T2 = T1 × (D2 ÷ D1)^1.06 from your recent best effort closest to the target distance. Pace is plain arithmetic, and period statistics are the average, lowest and highest daily value over days with data."
section: methods
order: 8
keywords: ["race prediction", "riegel", "predicted time", "pace calculator", "statistics"]
version: 1
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Riegel PS. Athletic records and human endurance. Am Sci. 1981;69(3):285-290."
  - "Vickers AJ, Vertosick EA. An empirical study of race times in recreational endurance runners. BMC Sports Sci Med Rehabil. 2016;8:26."
---
## Race time prediction

**Formula (Riegel):** T2 = T1 × (D2 ÷ D1)^1.06, where T1 is a time you ran over distance D1, and
T2 the predicted time over D2. The exponent 1.06 says that each doubling of distance costs a
little more than double the time, because the pace has to drop.

**Which result:** the best effort of the last 365 days (the best splits the watch records) closest to the target
distance. The closer the distances, the more reliable the prediction.

**Example:** 10 km in 50:00 gives 5 km in about 24:00, a half marathon in about 1:50:20 and a
marathon in about 3:50.

**Limits:**

- It assumes you trained for the longer distance. Without long runs and enough weekly volume,
  the marathon prediction from a 10 km is often too optimistic by 10 minutes and more; studies of
  recreational runners found that the marathon goes worse than Riegel predicts for most of them.
- Course, heat, wind and pacing change the result by minutes.
- The watch's own race predictor uses VO2 max and training history and can differ.

## Pace and time

Plain arithmetic: pace = time ÷ distance, time = pace × distance. For example a 4:45 per km pace
over 21.1 km is about 1:40:14.

## Period statistics

Average, lowest and highest daily value of one metric (resting heart rate, HRV, sleep, steps,
stress, Body Battery) over the asked period, counting only days with data. Days without data are skipped: a week with the watch off for two days is the average of five days.
