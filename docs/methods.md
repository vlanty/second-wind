# Methods

[← Back to README](../README.md)

How Second Wind calculates everything it shows as **our estimate**. Watch makers usually
calculate readiness, training status and recovery time with closed models and do not return them
through their APIs, so the bot uses open rules over common inputs, always labelled as Second
Wind's, never as the watch's values. Today the data come from Garmin watches; where a method
depends on the source, the article says so.

Each method is its own article, in English and Russian, kept with the knowledge base in
[`kb/en/methods/`](../kb/en/methods/) and [`kb/ru/methods/`](../kb/ru/methods/), and published on
the project site at <https://secondwind.vlant.me/methods/>. A test (`tests/test_methods_kb.py`)
checks that the numbers in both languages match the code.

| Method | English | Russian |
|---|---|---|
| Training load and load ratio | [training-load](../kb/en/methods/training-load.md) | [training-load](../kb/ru/methods/training-load.md) |
| Readiness | [readiness](../kb/en/methods/readiness.md) | [readiness](../kb/ru/methods/readiness.md) |
| Training status | [training-status](../kb/en/methods/training-status.md) | [training-status](../kb/ru/methods/training-status.md) |
| Recovery time | [recovery-time](../kb/en/methods/recovery-time.md) | [recovery-time](../kb/ru/methods/recovery-time.md) |
| Heart-rate zones | [hr-zones](../kb/en/methods/hr-zones.md) | [hr-zones](../kb/ru/methods/hr-zones.md) |
| Personal norms | [personal-norms](../kb/en/methods/personal-norms.md) | [personal-norms](../kb/ru/methods/personal-norms.md) |
| Nutrition | [nutrition](../kb/en/methods/nutrition.md) | [nutrition](../kb/ru/methods/nutrition.md) |
| Race predictions, pace, period statistics | [predictions](../kb/en/methods/predictions.md) | [predictions](../kb/ru/methods/predictions.md) |
| Performance condition: tried, not shown | [performance-condition](../kb/en/methods/performance-condition.md) | [performance-condition](../kb/ru/methods/performance-condition.md) |

The code is the reference: `secondwind/core/estimates.py`, `secondwind/core/baselines.py`,
`secondwind/core/nutrition.py`, `secondwind/core/athlete.py`,
`terraform/modules/secondwind/sql/v_training_load_daily.sql`. When a number changes there, it
changes in both languages of the article too.
