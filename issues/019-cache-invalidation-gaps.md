# 019 — Cached results are not invalidated when data changes

| Severity | Area | Status | Location |
|---|---|---|---|
| Medium | Caching | Open | `app/utils/cache.py:164-176, 246-256` |

## Problem

- `invalidate_similarity` deletes `similarity:*:{type}:{id}:v2`. That pattern requires a middle segment, so the content key `similarity:{type}:{id}:v2` is not matched. The `features:*` key is not covered either.
- Nothing calls `invalidate_similarity` or `invalidate_lead_score`, and there is no endpoint for the backend to do so.
- Even when fixed, it clears only the entry *of* a vehicle, not the other vehicles' lists that contain it.

Sold and deleted vehicles are already removed from cached lists by a query on every hit. Other changes are not seen: an old price or name can stay in collaborative results for up to 24 hours, and a new vehicle is missing until the entry expires.

## Reproduced

After `invalidate_similarity("car", 1)`, the keys `similarity:car:1:v2` and `features:car:1:v2` still exist.

## Suggested fix

Delete the exact keys instead of scanning, and add an endpoint that the backend calls when a vehicle or inquiry changes. Read `details` (price, year) from the database in the query that already runs on every hit.
