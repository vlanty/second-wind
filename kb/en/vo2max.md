---
id: vo2max
title: "VO2 max"
description: "What VO2 max is, what limits it, how far to trust the watch's estimate, and how to raise it."
summary: "VO2 max is the most oxygen the body can use; the watch estimates it from speed against heart rate. Watch the trend over weeks rather than single values."
section: training
keywords: ["vo2max", "vo2 max", "maximal oxygen uptake"]
version: 2
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Bassett DR, Howley ET. Limiting factors for maximum oxygen uptake and determinants of endurance performance. Med Sci Sports Exerc. 2000;32(1):70-84."
  - "Joyner MJ, Coyle EF. Endurance exercise performance: the physiology of champions. J Physiol. 2008;586(1):35-44."
  - "Bouchard C, An P, Rice T, et al. Familial aggregation of VO2max response to exercise training: results from the HERITAGE Family Study. J Appl Physiol. 1999;87(3):1003-1008."
  - "Helgerud J, Høydal K, Wang E, et al. Aerobic high-intensity intervals improve VO2max more than moderate training. Med Sci Sports Exerc. 2007;39(4):665-671."
  - "Hawkins S, Wiswell R. Rate and mechanism of maximal oxygen consumption decline with aging: implications for exercise training. Sports Med. 2003;33(12):877-888."
  - "Kodama S, Saito K, Tanaka S, et al. Cardiorespiratory fitness as a quantitative predictor of all-cause mortality and cardiovascular events in healthy men and women: a meta-analysis. JAMA. 2009;301(19):2024-2035."
  - "Molina-Garcia P, Notbohm HL, Schumann M, et al. Validity of estimating the maximal oxygen consumption by consumer wearables: a systematic review with meta-analysis and expert statement of the INTERLIVE Network. Sports Med. 2022;52(7):1577-1597."
  - "Firstbeat Technologies. Automated fitness level (VO2max) estimation with heart rate and speed data. White paper, 2014."
---
## What it is

VO2 max is the largest amount of oxygen the body can take up and use in a minute, per kilogram of
body weight (ml/kg/min). It is the ceiling of the aerobic engine: how much energy you can produce
with oxygen at full effort.

What limits it is mostly delivery: how much blood the heart pumps per beat, how much oxygen the
blood carries (haemoglobin), and how well the muscles take it up. Endurance training raises all
three, the heart most.

## Typical values

| | ml/kg/min |
|---|---|
| untrained adults | about 30–45, lower with age |
| regular recreational runners | about 45–55 |
| well-trained amateurs | 55–65 |
| elite endurance athletes | 70–85 |

Women's values are on average lower than men's at the same training level, because of body
composition and haemoglobin. Without training VO2 max falls by about 10% per decade after 30;
regular training slows this a lot.

## How the watch estimates it

In a lab VO2 max is measured on a treadmill with a mask, up to exhaustion. The watch cannot do that,
so it estimates it from how fast you run (or how much power you produce on a bike) at a given heart
rate during ordinary workouts: the faster at the same heart rate, the higher the estimate.

Studies of consumer watches found that on average they are a few units away from the lab, with
larger errors for individual people. The estimate gets worse when the relation between speed and
heart rate is disturbed:

- heat, humidity and dehydration (heart rate higher at the same pace);
- trails, hills, sand, snow, a treadmill;
- a poor heart-rate signal from the wrist;
- fatigue or illness.

That is why the watch's number often drops a little in summer and comes back in autumn.

## How to read it

- **Look at the trend over weeks.** A change of 1 unit is close to the estimate's noise; 2–3 units
  over a couple of months is real progress.
- **Weight counts.** VO2 max is per kilogram, so losing weight raises it without any change of the
  heart.
- **It is not the whole story.** Race results also depend on how high a share of VO2 max you can
  hold (the lactate threshold) and on how economically you run. Two runners with the same VO2 max
  can finish a marathon 20 minutes apart.

## How to raise it

- **A base of easy volume** grows the heart and the capillaries; it is the foundation for
  everything else (see [why run slowly](../easy-running/)).
- **Intervals in zone 5**, 3–5 minutes hard with equal or slightly shorter easy jogs, once a week
  in a build phase. In a classic study four 4-minute intervals at 90–95% of max heart rate raised
  VO2 max more than the same total work done steadily.
- **Patience.** Untrained people often gain 10–20% in a few months; trained ones gain much less.
  The response is partly in the genes: on the same plan some people improve a lot and some only a
  little.

## Why it matters beyond racing

Cardiorespiratory fitness is one of the strongest predictors of a long and healthy life: in large
studies people with higher fitness had markedly lower risk of death and cardiovascular disease.
Raising it from low to moderate gives the biggest gain.

## How the bot uses it

The bot shows the watch's latest VO2 max and its change over 28 days, and uses that change in
[training status](../../methods/training-status/): a rise of 1 or more with a normal load is
"productive", a fall with a normal load is "unproductive".
