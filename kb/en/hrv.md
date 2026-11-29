---
id: hrv
title: "HRV: heart rate variability"
description: "What HRV is, why the watch measures it at night, what moves it, how to read a drop and what to do about it."
summary: "HRV shows how evenly the heart beats: lower than your own range means recovery is not complete. One night says little; several low days, especially with a higher resting heart rate, are a reason to ease off."
section: recovery
bot_metric: hrv
keywords: ["hrv", "heart rate variability", "rmssd"]
version: 2
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Task Force of the European Society of Cardiology and the North American Society of Pacing and Electrophysiology. Heart rate variability: standards of measurement, physiological interpretation and clinical use. Circulation. 1996;93(5):1043-1065."
  - "Shaffer F, Ginsberg JP. An overview of heart rate variability metrics and norms. Front Public Health. 2017;5:258."
  - "Plews DJ, Laursen PB, Kilding AE, Buchheit M. Heart rate variability in elite triathletes, is variation in variability the key to effective training? A case comparison. Eur J Appl Physiol. 2012;112(11):3729-3741."
  - "Plews DJ, Laursen PB, Stanley J, Kilding AE, Buchheit M. Training adaptation and heart rate variability in elite endurance athletes. Sports Med. 2013;43(9):773-781."
  - "Kiviniemi AM, Hautala AJ, Kinnunen H, Tulppo MP. Endurance training guided individually by daily heart rate variability measurements. Eur J Appl Physiol. 2007;101(6):743-751."
  - "Vesterinen V, Nummela A, Heikura I, et al. Individual endurance training prescription with heart rate variability. Med Sci Sports Exerc. 2016;48(7):1347-1354."
  - "Pietilä J, Helander E, Korhonen I, Myllymäki T, Kujala UM, Lindholm H. Acute effect of alcohol intake on cardiovascular autonomic regulation during the first hours of sleep in a large real-world sample of Finnish employees. JMIR Ment Health. 2018;5(1):e23."
  - "Schmalenberger KM, Eisenlohr-Moul TA, Würth L, et al. A systematic review and meta-analysis of within-person changes in cardiac vagal activity across the menstrual cycle. J Clin Med. 2019;8(11):1946."
  - "Garmin. HRV Status (support article)."
---
## What HRV is

The heart does not beat like a metronome. Even at a steady 60 beats a minute the gaps between beats
differ: 0.95 s, 1.04 s, 0.98 s. Heart rate variability (HRV) is the size of these differences.

They come from the two branches of the nervous system that steer the heart. The "rest and digest"
branch (through the vagus nerve) slows the heart and changes the gaps beat by beat, for example with
each breath. The "fight or flight" branch speeds the heart up and makes the rhythm more even. When
the body is rested, the first branch has a lot of say and HRV is higher. Stress, illness, a hard
workout, alcohol or poor sleep shift the balance, and HRV drops.

So HRV is not a measure of fitness or health on its own. It is a sign of how calm the body's
control system is right now, compared with your usual.

## How the watch measures it

Most watches (Garmin, for example) measure HRV during sleep, when nothing else moves it: no steps, no coffee, no
conversations. The number is RMSSD in milliseconds, the most common measure of beat-to-beat
changes, averaged over the night.

- **The number itself is personal.** Among healthy adults nightly HRV ranges from about twenty to
  well over a hundred milliseconds. It falls with age and depends on genes, so 40 ms can be normal
  for one person and low for another. Comparing yours with a friend's says nothing.
- **Your range matters.** After a few weeks the watch learns your baseline range. On Garmin,
  for example, HRV status compares the average of the last 7 nights with it: **balanced** inside the range, **unbalanced**
  outside it, **low** and **poor** further below.
- **Different devices give different numbers.** A morning reading with a chest strap and an app
  measures something similar, but not the same, as a nightly average. Compare values only from the
  same device and method: that is why the bot rebuilds your norm after a change of watch.

## What moves it

Usually down:

- a hard or long workout the day before, and especially several in a row;
- alcohol: even one or two drinks lower HRV in the first hours of sleep, more drinks lower it more;
- a late heavy meal, heat, dehydration;
- an illness coming: HRV often drops a day or two before a sore throat or fever;
- psychological stress, a difficult day, travel and a new time zone, altitude;
- short or broken sleep.

In many women HRV is lower in the second half of the menstrual cycle, so a dip in those days is
expected and not a sign of poor recovery.

Usually up: an easy week, good sleep, a regular rhythm of life, and over months, aerobic training.

## How to read it

**A trend is worth more than a night.** Single nights jump by 10–20% for ordinary reasons. Studies
of endurance athletes use the 7-day average: it follows adaptation and fatigue far better than any
single value. The day-to-day swings also matter: when the numbers suddenly start to jump much more
than usual, the body is often struggling to absorb the training.

| What you see | What it usually means | What to do |
|---|---|---|
| Inside your range | recovery is going normally | train as planned |
| Below for one night | a hard day, a late dinner, alcohol, short sleep | usually nothing; check how you feel |
| Below for 3 days or more | fatigue is piling up, or an illness is coming | lower the intensity, sleep more, watch for symptoms |
| Below together with a higher resting heart rate | a stronger signal of the same | easy days until both return to the range |
| Above the range | often a rest week or a taper | usually fine; above together with fatigue and falling results deserves attention |

A high HRV is not always good. In very well-trained athletes during heavy blocks HRV can rise while
fatigue grows, and an unusually high night sometimes comes before an illness. Read it together with
how you feel and with resting heart rate.

## Training by HRV

Several studies let HRV decide the day: hard sessions when the morning HRV was in the usual range,
easy ones when it dropped. These groups improved as much as or more than groups on a fixed plan,
often with fewer hard sessions. The idea is simple: do the hard work when the body can absorb it.
It does not need a special plan: look at the range before a key workout, and move it a day if HRV
has been low for several days.

## How the bot uses it

- **[Readiness](../../methods/readiness/):** HRV is a quarter of the score; inside the range it gives
  full marks, below it the score falls steeply.
- **[Recovery time](../../methods/recovery-time/):** a night below the range adds 20%.
- **[Training status](../../methods/training-status/):** a low or unbalanced HRV status with a
  normal or high load means "strained".
- **[Personal norms](../../methods/personal-norms/):** the bot also calculates its own range from
  28 days to say how unusual today is.

## When HRV is not about training

HRV is not a medical test. Irregular rhythms (for example atrial fibrillation or frequent extra
beats) make the numbers meaningless and often oddly high. A feeling of palpitations, an irregular
pulse, dizziness or fainting is a reason to see a doctor, whatever the watch shows. See
[warning symptoms](../red-flags/).
