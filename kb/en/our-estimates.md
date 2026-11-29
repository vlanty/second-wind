---
id: our-estimates
title: "Readiness, status and recovery: Second Wind's estimates"
description: "What the bot's own estimates are and how they differ from the watch's own."
summary: "Readiness, training status and recovery time in the bot are Second Wind's open estimates from common inputs, not the watch's own values. The formulas are in the Methods section."
section: estimates
keywords: ["readiness", "training status", "recovery time", "our estimate"]
version: 1
reviewed:            # date of the human check (YYYY-MM-DD); the bot shows only reviewed articles
sources:
  - "Second Wind. Methods (kb/en/methods/)."
---
Watch makers usually calculate readiness, training status and recovery time with closed models and do not provide them through their APIs. So Second Wind calculates its own versions from the same kinds of inputs and always labels them "our estimate", not the watch's.

- **Readiness (0–100):** last night's sleep, sleep over 3 nights, HRV against your range, the load ratio and stress over 3 days.
- **Training status:** the VO2 max trend, the load ratio and HRV status, for example "productive" or "maintaining".
- **Recovery time:** a rough estimate from the load of recent workouts, adjusted by the morning's sleep and HRV.

They can differ from what the watch shows, and that is expected: the rules are simpler but open. All formulas and thresholds are in the [Methods](/methods/) section.
