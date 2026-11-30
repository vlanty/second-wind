---
id: personal-norms
title: "Personal norms"
description: "How the bot finds your own normal range of resting heart rate, night HRV and sleep duration."
summary: "Your norm is the median of the last 28 days, the range is the median ± 2.5 median absolute deviations, at least ±2 bpm, ±3 ms and ±30 min. Only days measured by the same watch and method count, and at least 14 such days are needed."
section: methods
order: 6
keywords: ["personal norm", "normal range", "baseline", "my norm"]
version: 1
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Leys C, Ley C, Klein O, Bernard P, Licata L. Detecting outliers: do not use standard deviation around the mean, use absolute deviation around the median. J Exp Soc Psychol. 2013;49(4):764-766."
  - "Plews DJ, Laursen PB, Stanley J, Kilding AE, Buchheit M. Training adaptation and heart rate variability in elite endurance athletes. Sports Med. 2013;43(9):773-781."
  - "Buchheit M. Monitoring training status with HR measures: do all roads lead to Rome? Front Physiol. 2014;5:73."
---
## What the bot shows

For resting heart rate, night HRV and sleep duration: your usual value and the range that is normal
for you, and whether today is inside, above or below it. Population norms say little here: resting
heart rate of 45 or 65 and HRV of 30 or 90 ms can all be healthy. What matters is how today
compares with your own weeks. Watches usually give a range only for HRV; the bot shows all three.

## How it is calculated

- **Window:** the last 28 days before today. Today is what is compared, so it is not in the window.
- **Same source and method:** only days measured the same way as the latest value count. Every
  value is stored with the watch and the way it was measured, so a new watch does not mix with the
  old one.
- **Norm:** the median of those days.
- **Range:** the median ± 2.5 × the median absolute deviation (the median of how far each day is
  from the median), at least ±2 bpm for resting heart rate, ±3 ms for HRV and ±30 min for sleep.
- **At least 14 days** are needed. After a change of watch the norm is rebuilt from the new days
  only, and the bot says how many of the 14 it already has.

## Example

Night HRV over 28 days: the median is 48 ms, and half of the days are within 4 ms of it. The range
is 48 ± 2.5 × 4 = 38–58 ms. A night of 41 is inside it; 35 is below.

## Why median and 2.5

- One night after a party or a race moves the average and the standard deviation a lot; the median
  and the median deviation hardly change. This is the usual robust way to find unusual values.
- 2.5 was chosen on the project author's own data (166–168 days since June 2026): with it 15% of days fell outside for
  resting heart rate, 10% for HRV and 20% for sleep. With 2.0 sleep fell outside on 27% of days,
  too often to mean anything.
- The floors keep a very stable person from getting a range so narrow that one beat is "outside".

## How to read it

- One day outside is common and usually explained by the evening before.
- Several days in a row, or two values at once (HRV below and resting heart rate above), are a
  real signal: an illness coming, accumulated fatigue, stress, heat.
- A slow shift of the norm itself over months is normal: it follows fitness, season and age.
