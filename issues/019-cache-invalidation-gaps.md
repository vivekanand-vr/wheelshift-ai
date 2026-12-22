# 019 — Cached results are not invalidated when data changes

| Severity | Area | Status | Location |
|---|---|---|---|
| Medium | Caching | Open | `app/utils/cache.py:143-155, 225-235` |

## Problem

- `invalidate_similarity` deletes `similarity:*:{type}:{id}:v1`. That pattern requires a middle segment, so the main key `similarity:{type}:{id}:v1` is not matched. The `features:*` key is not covered either.
- Nothing calls `invalidate_similarity` or `invalidate_lead_score`, and there is no endpoint for the backend to do so.
- Even when fixed, it clears only the entry *of* a vehicle, not the other vehicles' lists that contain it.

As a result, a sold vehicle can stay in collaborative results for up to 24 hours.

## Reproduced

After `invalidate_similarity("car", 1)`, the keys `similarity:car:1:v1` and `features:car:1:v1` still exist.

## Suggested fix

Delete the exact keys instead of scanning. Re-check the status of cached suggestions with one query on every hit, which solves the sold-vehicle case. Shorten the 24-hour TTL if that check is not added.
