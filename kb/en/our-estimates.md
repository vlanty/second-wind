---
id: our-estimates
title: "Readiness, status and recovery: Second Wind's estimates"
description: "What the bot's own estimates are, why it calculates them, how they differ from the watch's and how to use them."
summary: "Readiness, training status and recovery time in the bot are Second Wind's open estimates from common inputs, not the watch's own values. The formulas are in the Methods section."
section: estimates
keywords: ["readiness", "training status", "recovery time", "our estimate"]
version: 2
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Second Wind. Methods (kb/en/methods/)."
  - "Garmin. Training Readiness, Training Status and Recovery Time (support articles): the inputs Garmin lists."
---
## Why the bot has its own estimates

Watches turn the night's data and your training into a few simple verdicts: how ready you are
today, where your training is heading, how long to recover. Watch makers usually calculate them with
closed models and do not provide them through their APIs, so a coach that reads your data from the
watch does not get them.

Second Wind therefore calculates its own versions from the same kinds of inputs the makers describe:
sleep, HRV, resting heart rate, stress, training load and VO2 max. The rules are simple and open,
the same for every source of data, and published in full on this site.

## The three estimates

| Estimate | From | Answers |
|---|---|---|
| **Readiness** (0–100) | last night's sleep, sleep over 3 nights, HRV against your range, load ratio, stress over 3 days | how hard can today be? |
| **Training status** | VO2 max trend over 28 days, load ratio, HRV status | is training making me fitter? |
| **Recovery time** (hours) | load of the last workouts, this morning's sleep and HRV | when is the next hard session? |

Each one is described with its formula, an example and its limits in
[Methods](../../methods/): [readiness](../../methods/readiness/), [training
status](../../methods/training-status/), [recovery time](../../methods/recovery-time/).

## Always labelled

The bot always writes these as "our estimate", never as the watch's value. When it explains a
number, it shows what went into it, for example "sleep 78, HRV 100, load 100". That way you can see
why it says what it says and judge for yourself.

## Why they can differ from the watch

- **Different models.** The watch may weigh sleep or load differently, or use inputs it does not
  share. A difference of 10–20 readiness points or a different word for the training status is
  expected.
- **Simpler rules.** Ours are deliberately simple so that they can be checked. Simple does not mean
  worse at the everyday question "push or ease off?", but it is coarser.
- **Starting coefficients.** Recovery time uses starting values that will be tuned against the
  watch's own recovery time on real workouts.

If the watch and the bot disagree, look at the parts: which input is unusual today? That is more
useful than either single number.

## What is not shown

A daily "form today" score was tried on real runs and turned out to be noise, so the bot does not
show it: see [performance condition](../../methods/performance-condition/).

## How to use them

- **Readiness** is for choosing between the plan and an easier day. Below 50 for a couple of days,
  look at sleep and HRV first.
- **Training status** is for the direction over weeks, not for one day.
- **Recovery time** is about the next hard session, not about easy running.
- **How you feel counts as much.** A low estimate with good feelings is a reason for care, not a
  ban; a high one with a sore throat is not a green light.
