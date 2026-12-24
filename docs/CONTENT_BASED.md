# Content-based similarity

Compares vehicles by their attributes. It needs no client history, so it works from the first day.

**Source:** `app/services/content_similarity.py`, `app/services/feature_engineering.py`

![Content-based similarity](images/content-similarity-flow.png)

## Candidates

A vehicle is compared when it has the same type (car or motorcycle), is not `SOLD`, and costs within ±15 % of the source (`PRICE_BAND_PERCENTAGE`). If the source has no price, the price filter is skipped. At most 500 candidates are compared.

## Feature vector

![Feature vector](images/feature-vector.png)

Categories become numbers through fixed codes:

| Feature | Codes |
|---|---|
| Fuel | PETROL 0 · DIESEL 1 · ELECTRIC 2 · HYBRID 3 · CNG 4 · LPG 5 |
| Transmission | MANUAL 0 · AUTOMATIC 1 · AMT 2 · CVT 3 · DCT 4 |
| Car body type | SEDAN 0 · SUV 1 · HATCHBACK 2 · COUPE 3 · CONVERTIBLE 4 · WAGON 5 · VAN 6 · TRUCK 7 |
| Motorcycle type | MOTORCYCLE 0 · SCOOTER 1 · SPORT_BIKE 2 · CRUISER 3 · OFF_ROAD 4 · TOURING 5 · NAKED 6 · CAFE_RACER 7 · DIRT_BIKE 8 · MOPED 9 |

Upper and lower case do not matter. An unknown value gets code 0. A missing year counts as 2020.

## Score

The score is the cosine similarity of the two weighted vectors, from 0 to 1. It measures the *angle* between them, not their size, so most scores are above 0.9 and small differences decide the order.

## Reasons

All conditions that apply are joined with commas:

| Condition | Text |
|---|---|
| Same make | `same brand` |
| Price differs by less than 5 % / 10 % | `similar price` / `nearby price` |
| Same body or motorcycle type | `same suv type` |
| Year differs by at most 1 / 3 | `same model year` / `recent model` |
| Same fuel | `petrol fuel` |
| None of the above, score above 0.8 / otherwise | `matching features` / `similar segment` |

## Limitations

- Brand does not influence the score, year and price barely do, and some body types are unknown ([007](../issues/007-content-similarity-does-not-rank-well.md)).
- Missing body or fuel types can cause a 500 ([001](../issues/001-null-body-type-crashes-similarity.md)), as can near-identical vehicles ([002](../issues/002-score-above-one-returns-500.md)).
- Reserved or otherwise unavailable vehicles are suggested ([013](../issues/013-unavailable-vehicles-recommended.md)).
