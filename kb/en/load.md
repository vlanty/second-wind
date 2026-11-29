---
id: load
title: "Training load: acute, chronic and their ratio"
description: "What training load is, how to grow it without getting hurt, and how to read acute load, chronic load and their ratio."
summary: "Acute load is the last 7 days, chronic the weekly average over 28; a ratio of 0.8–1.4 is the usual range. Treat it as a hint about sudden changes, not a reliable injury predictor."
section: training
keywords: ["load", "training load", "acute load", "chronic load", "acwr", "load ratio"]
version: 2
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Gabbett TJ. The training-injury prevention paradox: should athletes be training smarter and harder? Br J Sports Med. 2016;50(5):273-280."
  - "Impellizzeri FM, Tenan MS, Kempton T, Novak A, Coutts AJ. Acute:chronic workload ratio: conceptual issues and fundamental pitfalls. Int J Sports Physiol Perform. 2020;15(6):907-913."
  - "Foster C, Florhaug JA, Franklin J, et al. A new approach to monitoring exercise training. J Strength Cond Res. 2001;15(1):109-115."
  - "Buist I, Bredeweg SW, van Mechelen W, Lemmink KA, Pepping GJ, Diercks RL. No effect of a graded training program on the number of running-related injuries in novice runners: a randomized controlled trial. Am J Sports Med. 2008;36(1):33-39."
  - "Nielsen RO, Parner ET, Nohr EA, Sørensen H, Lind M, Rasmussen S. Excessive progression in weekly running distance and risk of running-related injuries: an association which varies according to type of injury. J Orthop Sports Phys Ther. 2014;44(10):739-747."
---
## What load is

Load is how much a workout asked of the body. Distance or time alone do not say it: an hour of easy
jogging and an hour of hill repeats are very different. So load combines **how long** and **how
hard**:

- **Watches** estimate it from heart rate, usually as EPOC: how much extra oxygen the body needs
  after the effort. An easy hour gives 60–120, a tempo run 130–200, a half marathon 300 and more.
- **Without a watch** the simplest method works surprisingly well: minutes × how hard it felt on a
  scale of 0–10 (session RPE). 60 minutes at 4 is 240, 40 minutes at 8 is 320.

Load from different watches and methods is on different scales; compare it only with itself.

## Acute, chronic and the ratio

- **Acute load:** the sum of the last 7 days, the fatigue you carry now.
- **Chronic load:** the average week over the last 28 days, what your body is used to.
- **Ratio:** acute ÷ chronic.

| Ratio | Meaning |
|---|---|
| below 0.8 | less than usual: a recovery week, a taper, or form starting to fade |
| 0.8–1.4 | the usual range: training grows at a pace the body knows |
| above 1.4–1.5 | a sharp jump: a race week, a training camp, or too much too soon |

## How much to add

The best-known rule says "no more than 10% a week". It is a reasonable habit, but it is folk wisdom
rather than a law: in a trial with novice runners a careful 10% plan did not have fewer injuries
than a faster one. What does go together with more injuries is a sudden big jump: in another study
runners who increased weekly distance by more than 30% got hurt more often, especially with
overuse injuries such as runner's knee and shin problems.

Practical rules that hold up:

- **Grow steadily, not in jumps.** Several small steps are safer than one big one.
- **One thing at a time.** Add volume or intensity, not both in the same week.
- **An easier week every 3–4 weeks**, with about a third less volume, lets fatigue go and
  adaptation catch up.
- **After a break** start below where you stopped: chronic load has dropped, and the old volume is
  now a jump.
- **Bones and tendons adapt slower than heart and lungs.** Fitness can feel ready for more before
  the legs are.

## How to read the ratio

The ratio came from team sports, where sudden spikes in load went together with more injuries. Later
analyses showed it is a crude tool: the result depends on how it is calculated, and for one person
it does not predict an injury. Use it as a sign that the load has jumped, and look at it together
with how you feel, sleep, [HRV](../hrv/) and [resting heart rate](../resting-hr/):

- a high ratio with good sleep and HRV in range after a planned hard week: fine;
- a high ratio with poor sleep, low HRV and heavy legs: time for easy days;
- a low ratio for weeks without a plan: form is fading.

## How the bot uses it

The bot adds up the watch's per-workout load into acute and chronic load and their ratio, and
uses the ratio in [readiness](../../methods/readiness/) and [training
status](../../methods/training-status/). The calculation is in the method [training
load](../../methods/training-load/).
