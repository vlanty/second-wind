---
id: zones
title: "Heart rate zones and lactate threshold"
description: "What the five zones mean in the body, where the thresholds are, how to find yours and how to use zones in training."
summary: "Five heart rate zones from easy to all-out; most training time belongs in zones 1–2. Zones set from the lactate threshold are the most accurate."
section: training
keywords: ["zones", "heart rate zones", "lthr", "lactate threshold", "threshold"]
version: 2
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Seiler S. What is best practice for training intensity and duration distribution in endurance athletes? Int J Sports Physiol Perform. 2010;5(3):276-291."
  - "Faude O, Kindermann W, Meyer T. Lactate threshold concepts: how valid are they? Sports Med. 2009;39(6):469-490."
  - "Foster C, Porcari JP, Anderson J, et al. The talk test as a marker of exercise training intensity. J Cardiopulm Rehabil Prev. 2008;28(1):24-30."
  - "Friel J. The Triathlete's Training Bible. 4th ed. VeloPress; 2016."
---
## Why zones

"Easy" and "hard" are slippery words: on a good day a hard pace feels easy, on a tired day an easy
run turns into a workout. Zones tie intensity to what the body actually does, so that a zone 2 run
means the same thing every time and the plan can mix easy and hard days on purpose.

## Two thresholds behind the zones

As effort rises, the body passes two turning points:

- **The first threshold** (aerobic, or first ventilatory threshold). Below it the body runs almost
  entirely on aerobic energy, lactate stays near resting levels and breathing is calm. You can
  talk in full sentences. This is where the aerobic base is built.
- **The second threshold** (lactate threshold, or second ventilatory threshold). Above it lactate
  builds up faster than it is cleared, breathing gets heavy and the effort can be held for minutes
  rather than hours. For a trained runner it is roughly the pace that can be held for about an hour.

The five zones are a finer split of these three domains:

| Zone | How it feels | What it trains |
|---|---|---|
| 1 | very easy, recovery | blood flow, recovery between hard days |
| 2 | easy, full sentences | aerobic base: capillaries, mitochondria, fat use, the heart |
| 3 | "comfortably hard", short sentences | tempo; useful, but easy to overdo |
| 4 | around the lactate threshold, a few words | the pace you can hold for about an hour |
| 5 | above the threshold, no talking | VO2 max, short intervals |

## The talk test

Without a watch, speech is a surprisingly good guide: if you can speak comfortably in full
sentences, you are below the first threshold; if you can say only a few words, you are near or
above the second. It is a good way to check whether your zone 2 is really easy.

## Finding your threshold

Zones from the threshold heart rate fit your body best, because the threshold moves with fitness
while max heart rate hardly does. Ways to find it:

- **A lab test** with lactate or breathing gas measurements: most precise.
- **A 30-minute solo time trial** on a flat route after a good warm-up: the average heart rate of
  the last 20 minutes is close to the threshold heart rate.
- **The watch's own estimate**, which many models make during runs with a chest strap.

Zones from max heart rate work when max heart rate is real (measured at the end of a hard race or
test). The 220 − age formula can be off by 10–20 beats, and zones built on it are off just as
much.

## Using zones well

- **Most time in zones 1–2.** About 80% of training time is easy for most endurance athletes, see
  [why run slowly](../easy-running/).
- **Hard days hard, easy days easy.** Zone 3 "by default" on every run is the most common mistake.
- **Heart rate lags.** In intervals of 1–3 minutes it does not catch up; there, pace, power or
  feel are better guides, and heart rate is checked afterwards.
- **Cardiac drift.** On long or hot runs heart rate creeps up at the same pace. Slow down to stay
  in the zone, or accept the drift on long runs.
- **Wrist sensors** can lock onto cadence or lose contact in the cold; a chest strap is more
  reliable for intervals.

## How the bot uses zones

The bot takes your zones from the watch and calculates time in zone from them; without them it
calculates them from your threshold, resting heart rate or max heart rate. The rules are in the
method [heart-rate zones](../../methods/hr-zones/).
