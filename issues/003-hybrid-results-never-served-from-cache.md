# 003 — The hybrid endpoint never uses its cached results

| Severity | Area | Status | Location |
|---|---|---|---|
| High | Caching | Open | `app/api/v1/similarity.py:152-175`; `app/utils/cache.py:91-115` |

## Problem

`GET /api/ai/vehicles/similar` reads only the `similarity:precomputed:*` key, but writes its result to `similarity:{type}:{id}:v1`. Nothing calls `set_precomputed_similarity`: the Celery job (`app/tasks/precompute.py`) described in earlier docs does not exist.
Every backend call therefore recomputes both engines. This is the only similarity endpoint the backend uses in production flows.
The write also overwrites the content endpoint's entry, because both use the same key.

## Reproduced

Three identical requests return `cached: false, false, false`, while `similarity:car:1:v1` is present in Redis.

## Suggested fix

Give hybrid its own key (for example `similarity:hybrid:{type}:{id}:v1`) and read it after the precomputed key. Fix [004](004-limit-missing-from-cache-key.md) and [019](019-cache-invalidation-gaps.md) at the same time, because they would start to affect this endpoint. Then either add the precompute job or remove its settings.
