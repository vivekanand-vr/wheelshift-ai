# 014 — An unknown vehicle id returns 200 with an empty list

| Severity | Area | Status | Location |
|---|---|---|---|
| Medium | API | Open | `app/api/v1/similarity.py`; `app/services/content_similarity.py:46-49` |

## Problem

Lead scoring returns 404 for an unknown inquiry, but similarity returns `200` with no suggestions and `method: "hybrid"`. Callers cannot tell "no similar vehicles" from "no such vehicle".

## Reproduced

`vehicleId=99999` → `200 {"suggestions": [], "method": "hybrid"}`.

## Suggested fix

Return 404 when the source vehicle does not exist. The backend already treats 4xx as "unavailable".
