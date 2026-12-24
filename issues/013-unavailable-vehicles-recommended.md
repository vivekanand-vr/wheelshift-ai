# 013 — Vehicles that cannot be sold are recommended

| Severity | Area | Status | Location |
|---|---|---|---|
| Medium | Similarity engine | Open | `app/services/content_similarity.py:42-43, 125-126`; `app/services/collaborative_similarity.py:44-45, 79-80` |

## Problem

Only `SOLD` is excluded. Cars that are `RESERVED` or in `MAINTENANCE`, and motorcycles that are `RESERVED`, `EXPORTED`, `DAMAGED`, `ON_HOLD`, `TRANSFER_PENDING`, `INSPECTION_PENDING` or in `MAINTENANCE`, can all be suggested.
In addition, the collaborative engine takes the best `limit × 2` ids *before* the status filter, so it can return too few results when many of those are sold.

## Reproduced

A motorcycle with status `EXPORTED` and one `RESERVED` were both returned.

## Suggested fix

Use an allow-list (`AVAILABLE`, plus any status the business wants) and apply it in the query before trimming.
