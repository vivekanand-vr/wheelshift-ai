# 005 — Most real inquiry types are scored as "unknown"

| Severity | Area | Status | Location |
|---|---|---|---|
| High | Lead scoring | Open | `app/services/lead_scoring.py:19-26, 189-196` |

## Problem

`inquiry_type` is free text (up to 64 characters) in the backend: there is no enum. The scorer recognises six exact values, and everything else gets the minimum of 3 points out of 20.

| Value used by the backend's seed script, docs, tests or Postman files | Points today | Likely intent |
|---|---|---|
| `TEST_DRIVE_REQUEST` | 3 | 20 |
| `FINANCING_INQUIRY` | 3 | 15 |
| `PURCHASE` | 3 | 18 |
| `VEHICLE_INFO`, `GENERAL` | 3 | 5 |
| `TEST_DRIVE`, `PRICE_NEGOTIATION` | 20 / 18 | correct |

Of the 15 inquiries in `scripts/seed_inquiries.sh`, only the 2 `PRICE_NEGOTIATION` rows match. A test-drive request loses 17 points, enough to move a Hot lead to Warm.

## Reproduced

`_signal_inquiry_type` returns 3 for `GENERAL`, `PURCHASE` and `Test Drive`.

## Suggested fix

Agree one list with the backend, ideally as an enum there. Until then, normalise the text (upper case, spaces to `_`) and add the aliases above. Log unknown values so gaps are visible.
