# 001 — Similarity returns 500 when body type or fuel type is NULL

| Severity | Area | Status | Location |
|---|---|---|---|
| High | Similarity engine | Open | `app/services/content_similarity.py:224-227, 237-238` |

## Problem

`_generate_reasons` compares the source and candidate values and then calls `.lower()` on the source value. When both are `NULL`, the comparison is true and `None.lower()` raises `AttributeError`.
`car_models.body_type` and `car_models.fuel_type` are nullable, and the backend's catalogue seed (`V16__Seed_Car_Models.sql`) contains 6 models with a `NULL` body type.
One such pair fails the whole request, so the backend shows no recommendations for that car.

## Reproduced

Two cars of a model with `body_type = NULL`, same price band, `GET /api/ai/vehicles/similar`:

```
500 {"detail":"Error computing similarity: 'NoneType' object has no attribute 'lower'"}
```

## Suggested fix

Only add the reason when the source value is set, for body type, vehicle type and fuel type. Add a unit test with `None` values.
