# 007 — Content scores barely distinguish vehicles

| Severity | Area | Status | Location |
|---|---|---|---|
| High | Similarity engine | Open | `app/services/feature_engineering.py:22-43, 237-270` |

## Problem

The vector has design problems that together make the ranking unreliable:

1. **Brand is not used.** `WEIGHT_BRAND` (0.20) multiplies the transmission code. Make affects only the reason text.
2. **Categories are treated as numbers.** `PETROL = 0 … LPG = 5` makes diesel "closer" to petrol than electric is, and AMT further from manual than automatic. Codes of 0 (petrol, manual, sedan) add nothing to the vector.
3. **Cosine ignores magnitude.** Year dominates the vector, so differences in year or price almost disappear.
4. **Common body types are unmapped.** `MUV`, `MPV`, `Crossover`, `Sports` and `Pick-up` fall back to 0, which is `SEDAN`. That is 86 of about 1,200 seeded models.
5. `WEIGHT_TEXT_SIMILARITY` and the normalised `engine_cc` are never used.

## Measured

Source: petrol, manual, sedan, 2020, 40,000 km, ₹10 lakh.

| Candidate | Score |
|---|---|
| Same, but model year 2005 | 0.9991 |
| Same, but an MUV | 1.0000 |
| Same, but an SUV | 0.9899 |
| Same, but price × 5 (price band ignored) | 0.9887 |
| Same, but automatic | 0.9341 |
| Same, but DCT | 0.5473 |

A 15-year age gap costs 0.0009, while a different gearbox costs up to 0.45.

## Suggested fix

Replace cosine with a weighted sum of per-feature similarities: `1 − |a − b| / range` for numbers, and equal / not equal for make, fuel, transmission and body type. This uses the existing weights as their names suggest and yields 0–1 directly. Changing it alters every score, so review the results with the business first.
