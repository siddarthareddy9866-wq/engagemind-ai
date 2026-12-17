# 3-minute demo script

**Before you start:** run `pytest tests/test_live.py`. Load the demo data and press *Retain experiences now*
once (too slow to do live). Select NimbusStack. Rehearse with real keys and note what the model actually says.

| Time | Screen | Say |
|---|---|---|
| 0:00-0:20 | Dashboard | "Businesses post a lot and forget what they learned. EngageMind remembers. This demo data is synthetic." |
| 0:20-0:45 | Analytics | "Python does all the maths. Engagement rate is likes, comments and shares over reach. These are correlations, not causes." |
| 0:45-1:15 | Memory center, Records | "Notable posts, patterns and team lessons are retained in Hindsight, one bank per business. Here is what it extracted." |
| 1:15-2:10 | Before vs after | "Same data, same question, same model. Only the right side recalls memory." Run it. Point at recalled memories and the difference table. If the choice is the same, say so. |
| 2:10-2:40 | AI agent | Ask a question, record an outcome, retain it. "That is now an experience." Press *Ask again*. |
| 2:40-3:00 | Memory center, Reflect | "Reflect summarises patterns across experiences. If Hindsight is down, the app says so and never fakes memory." |

**Likely judge questions**
- *Why not just put SQLite in the prompt?* We do send current metrics. Hindsight holds accumulated experience,
  extracts facts, and retrieves only what is relevant to the question.
- *Can one business see another's memory?* Each has its own bank, chosen by the app.
- *Does memory make advice better?* It makes it informed by history. Proving better needs real posting results.
