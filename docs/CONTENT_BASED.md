# Content-based similarity

Compares vehicles by their attributes. It needs no client history, so it works from the first day.

**Source:** `app/services/content_similarity.py`

![Content-based similarity](images/content-similarity-flow.png)

## Candidates

A vehicle is compared when it has the same type (car or motorcycle), is `AVAILABLE`, and costs within ±15 % of the source (`PRICE_BAND_PERCENTAGE`). If the source has no price, the price filter is skipped. At most 500 candidates are compared, those closest in price first.

## Score

![Content score](images/content-score.png)

Each attribute is compared on its own and gives a similarity from 0 to 1. The score is their weighted average, so 1 means no difference in any attribute.

- **Price, year and mileage** lose similarity evenly up to a limit: the price band (15 %), 10 years and 100,000 km.
- **Brand, body type, fuel and transmission** are equal or not. Upper and lower case do not matter, and any value works, so new body types need no change here.
- Attributes that are unknown for the source vehicle are left out. If only the other vehicle lacks the value, it counts as different.

### Example

The source is a petrol, manual Hyundai SUV from 2020 with 40,000 km for ₹10 lakh:

| Candidate differs only in | Score |
|---|---|
| Nothing | 1.00 |
| Transmission | 0.95 |
| Fuel | 0.90 |
| Price ₹10.75 lakh | 0.875 |
| Body type | 0.85 |
| Model year 2005 | 0.85 |
| Brand | 0.80 |

The weights are the `WEIGHT_*` [settings](CONFIGURATION.md#similarity). They do not need to add up to 1.

## Reasons

All conditions that apply are joined with commas:

| Condition | Text |
|---|---|
| Same make | `same brand` |
| Both prices known, and less than 5 % / 10 % apart | `similar price` / `nearby price` |
| Same body or motorcycle type | `same suv type` |
| Year differs by at most 1 / 3 | `same model year` / `recent model` |
| Same fuel | `petrol fuel` |
| None of the above | `similar segment` |

## Limitations

- The weights and limits are set by judgement. Review the resulting order with the business.
