# 002 — Nearly identical vehicles can return 500 because the score exceeds 1

| Severity | Area | Status | Location |
|---|---|---|---|
| High | Similarity engine | Open | `app/services/content_similarity.py:104, 184`; `app/schemas/responses.py:19` |

## Problem

Cosine similarity of parallel vectors can come out as `1.0000000000000002` because of floating-point rounding. The response schema requires `score <= 1`, so FastAPI rejects the service's own response.
This affects `/similar/content`, and `/similar` whenever the result is content-only (no rounding is applied on that path). The best matches, two units of the same model, are the ones that trigger it.

## Reproduced

Two cars with the same model, price, year (2005) and mileage (55,000 km). The 7th year/mileage combination tried failed:

```
500  'score' … Input should be less than or equal to 1, 'input': 1.0000000000000002
```

## Suggested fix

Clamp and round where the score is produced: `score = round(min(max(float(similarity), 0.0), 1.0), 4)`. Clamping at 0 also covers vehicles older than 1980, whose normalised year is negative.
