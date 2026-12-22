# 014 — An unknown vehicle id returns 200 with an empty list

| Severity | Area | Status | Location |
|---|---|---|---|
| Medium | API | Open | `app/api/v1/similarity.py`; `app/services/content_similarity.py:46-49` |

## Problem

Lead scoring returns 404 for an unknown inquiry, but similarity returns `200` with no suggestions and `method: "hybrid"`, and stores that in Redis. Callers cannot tell "no similar vehicles" from "no such vehicle". If the vehicle is created within 30 minutes, the content endpoint can keep returning the empty result.

## Reproduced

`vehicleId=99999` → `200 {"suggestions": [], "method": "hybrid"}`, and the key `similarity:car:99999:v1` is created.

## Suggested fix

Return 404 when the source vehicle does not exist, and do not cache empty results (or use a short TTL). The backend already treats 4xx as "unavailable".
