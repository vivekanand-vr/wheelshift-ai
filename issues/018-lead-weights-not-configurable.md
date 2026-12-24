# 018 — Lead scoring weights are only partly configurable

| Severity | Area | Status | Location |
|---|---|---|---|
| Medium | Lead scoring | Open | `app/services/lead_scoring.py:182-292`; `app/config.py:62-68`; `app/schemas/responses.py:44-51` |

## Problem

- `LS_WEIGHT_INQUIRY_TYPE`, `LS_WEIGHT_RESERVATION` and `LS_WEIGHT_RESPONSE_ENGAGE` are never read.
- The other three change only the top tier; lower tiers (22, 15, 10 …) are fixed. Setting purchase history to 20 would make 2 purchases (22) worth more than 3 (20).
- Raising a weight above its default breaks the endpoint, because the response schema has fixed maximums.
- None of the `LS_*` variables, nor `CACHE_TTL_LEAD_SCORE`, are in `.env.example`.

## Reproduced

With `LS_WEIGHT_PURCHASE_HISTORY=40`, scoring a client with 3 or more purchases returns 500 (`Input should be less than or equal to 30`).

## Suggested fix

Express each tier as a fraction of the weight, take the schema limits from the settings, and check at startup that the weights add up to 100. Alternatively, remove the settings and keep constants.
