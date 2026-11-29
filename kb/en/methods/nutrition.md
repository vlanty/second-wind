---
id: nutrition
title: "Nutrition estimates"
description: "How the bot estimates daily energy, carbohydrate and protein, and fuelling during exercise."
summary: "Daily energy is resting energy by Mifflin–St Jeor × 1.2 plus the watch's average training calories over 7 days. Carbohydrate is 3–10 g/kg depending on training time, protein 1.2–2.0 g/kg, and during exercise 30–90 g of carbohydrate per hour depending on duration. General guidance, not a diet."
section: methods
order: 7
keywords: ["calories", "energy needs", "carbohydrate", "protein", "fuelling"]
version: 1
reviewed: 2026-11-29   # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Mifflin MD, St Jeor ST, Hill LA, Scott BJ, Daugherty SA, Koh YO. A new predictive equation for resting energy expenditure in healthy individuals. Am J Clin Nutr. 1990;51(2):241-247."
  - "Thomas DT, Erdman KA, Burke LM. American College of Sports Medicine Joint Position Statement. Nutrition and athletic performance. Med Sci Sports Exerc. 2016;48(3):543-568."
  - "Jeukendrup A. A step towards personalized sports nutrition: carbohydrate intake during exercise. Sports Med. 2014;44(Suppl 1):S25-S33."
  - "Mountjoy M, Ackerman KE, Bailey DM, et al. 2023 International Olympic Committee's (IOC) consensus statement on Relative Energy Deficiency in Sport (REDs). Br J Sports Med. 2023;57(17):1073-1097."
---
## What the bot shows

How much energy, carbohydrate and protein a day suits your recent training, and how much to take
during a long workout or race. These are ranges from sports-nutrition position stands (ACSM,
Academy of Nutrition and Dietetics and Dietitians of Canada, 2016; IOC consensus), not an
individual diet or a medical prescription.

## Daily energy

Needs age, weight, height and sex in `/profile`; without them the bot asks for them instead of
guessing.

1. **Resting energy** (Mifflin–St Jeor): 10 × weight (kg) + 6.25 × height (cm) − 5 × age, +5 for
   men, −161 for women.
2. **× 1.2** for daily life without training.
3. **+ training energy:** the average per day over the last 7 days, from the watch.

## Carbohydrate and protein

| Average training time per day, last 7 days | Carbohydrate, g per kg a day |
|---|---|
| under 45 min | 3–5 |
| 45 min to 1.5 h | 5–7 |
| more | 6–10 |

Protein: 1.2–2.0 g per kg a day, spread over 3–5 meals.

## During exercise

| Duration | Carbohydrate per hour |
|---|---|
| under 1 h | not needed |
| 1–2.5 h | 30–60 g |
| over 2.5 h | 60–90 g, glucose and fructose mixed |

Fluid 400–800 ml per hour, nearer the top in heat; sodium 300–600 mg per hour. Try race fuelling
in training first: the gut gets used to it.

## Example

A 40-year-old man, 70 kg, 175 cm, training on average 50 minutes and 400 kcal a day:

- resting energy 700 + 1,094 − 200 + 5 ≈ 1,600 kcal;
- × 1.2 ≈ 1,920 kcal;
- + 400 ≈ **2,320 kcal a day**;
- carbohydrate 5–7 g/kg = 350–490 g; protein 1.2–2.0 g/kg = 84–140 g;
- a 2-hour long run: 30–60 g of carbohydrate per hour, 60–120 g in total.

## Limits

- Mifflin–St Jeor is off by about 10% for many people, more for very muscular or very lean ones.
- The watch's calories are rough, especially for strength training and pilates.
- Weight trend tells more than any formula: if weight drops while you eat "by the numbers", you eat
  too little. Long-term low energy harms hormones, bones and performance (RED-S), and missed
  periods, frequent injuries or constant fatigue are reasons to see a doctor.
- The model sees the daily estimate in the athlete note, so answers with conditions ("what should I
  eat before tomorrow's long run?") use the same numbers. Sex is also used for the grammar of
  Russian answers; without it the answers stay neutral.
