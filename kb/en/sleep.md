---
id: sleep
title: "Sleep and sleep score"
description: "Why sleep is the main recovery tool, how much an athlete needs, how accurate the watch's stages are and what helps."
summary: "Most recovery happens in sleep; athletes are advised 7–9 hours. Stages from a wrist device are approximate, so a regular bedtime, a cool dark room and no late alcohol matter more than exact minutes."
section: recovery
bot_metric: sleep
keywords: ["sleep", "sleep score", "deep sleep", "rem"]
version: 2
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Walsh NP, Halson SL, Sargent C, et al. Sleep and the athlete: narrative review and 2021 expert consensus recommendations. Br J Sports Med. 2021;55(7):356-368."
  - "Fullagar HHK, Skorski S, Duffield R, Hammes D, Coutts AJ, Meyer T. Sleep and athletic performance. Sports Med. 2015;45(2):161-186."
  - "Mah CD, Mah KE, Kezirian EJ, Dement WC. The effects of sleep extension on the athletic performance of collegiate basketball players. Sleep. 2011;34(7):943-950."
  - "Milewski MD, Skaggs DL, Bishop GA, et al. Chronic lack of sleep is associated with increased sports injuries in adolescent athletes. J Pediatr Orthop. 2014;34(2):129-133."
  - "de Zambotti M, Cellini N, Goldstone A, Colrain IM, Baker FC. Wearable sleep technology in clinical and research settings. Med Sci Sports Exerc. 2019;51(7):1538-1557."
  - "Drake C, Roehrs T, Shambroom J, Roth T. Caffeine effects on sleep taken 0, 3, or 6 hours before going to bed. J Clin Sleep Med. 2013;9(11):1195-1200."
  - "Stutz J, Eiholzer R, Spengler CM. Effects of evening exercise on sleep in healthy participants: a systematic review and meta-analysis. Sports Med. 2019;49(2):269-287."
---
## Why sleep matters

Training is only the signal; the body gets fitter while it recovers, and most of that happens in
sleep. During the night growth hormone peaks, muscles repair, the nervous system calms down and
memory, including movement skills, is consolidated.

Short sleep shows quickly:

- endurance and repeated efforts get worse, and the same pace feels harder;
- reaction, decisions and mood suffer;
- the risk of injury and of catching a cold goes up: in one study of young athletes those who
  slept less than 8 hours were injured noticeably more often.

The other way works too: when college basketball players extended their sleep to about 10 hours
in bed for several weeks, their sprint times and shooting improved.

## How much

Adults are advised 7–9 hours; athletes in heavy training often need the upper end and more. A
simple check: if you fall asleep within minutes anywhere, need an alarm every day and sleep much
longer at weekends, you are probably short of sleep.

A night consists of 4–6 cycles of about 90 minutes. Deep sleep dominates the first half of the
night, REM the second, so cutting the morning short takes mostly REM, and going to bed late takes
some deep sleep.

## What the watch measures

The watch estimates sleep from movement and heart rate (and on many models HRV, breathing and
skin temperature):

- **Sleep or awake:** fairly accurate.
- **Stages** (light, deep, REM): approximate. Compared with a sleep lab, wrist devices often
  misplace a sizeable share of stages, so 52 minutes of deep sleep tonight against 68 yesterday
  is not a real difference.
- **Sleep score (0–100):** a maker's own summary of duration, stages and how restless the night
  was. Scales differ between makers; within one watch it is a good everyday summary.

Look at trends over a week and at duration and regularity first, then at the score, and at stages
last.

## What helps

- **A regular schedule:** going to bed and getting up at about the same time, weekends included,
  matters more than any single trick.
- **A cool, dark, quiet room**, about 16–19 °C.
- **Caffeine before lunch:** even coffee 6 hours before bed can cut sleep by an hour.
- **No alcohol late:** it helps to fall asleep, but breaks up the second half of the night and
  cuts REM. The watch usually shows it as a lower HRV and a higher resting heart rate.
- **No heavy meal right before bed;** a light snack is fine.
- **Evening training is fine** for most people; only very hard efforts in the last hour before bed
  can delay sleep.
- **A nap of 20–30 minutes** after a short night restores alertness without grogginess.
- **Before a race:** a poor night right before it is common and costs little. The nights before
  matter more, so bank sleep in the last week.

## How the bot uses it

- **[Readiness](../../methods/readiness/):** last night's sleep score is 25% of the score, the
  average of three nights another 15%.
- **[Recovery time](../../methods/recovery-time/):** a sleep score below 60 adds 15%; a good night
  with HRV in range takes off 10%.
- **[Personal norms](../../methods/personal-norms/):** your usual sleep duration and its range.

## When it is about health

Loud snoring with pauses in breathing, waking up gasping, or strong daytime sleepiness despite
enough hours can be sleep apnoea. Trouble falling or staying asleep at least three nights a week
for months is insomnia. Both are treatable; see a doctor rather than a watch.
