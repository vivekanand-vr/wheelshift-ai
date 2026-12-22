# 006 — A fulfilled reservation scores lower than a cancelled one

| Severity | Area | Status | Location |
|---|---|---|---|
| High | Lead scoring | Open | `app/services/lead_scoring.py:28-34` |

## Problem

The backend added `ReservationStatus.FULFILLED` (migration V29) for reservations that became a sale. The scorer does not know it, so it is worth 0 points, while `CANCELLED` and `EXPIRED` are worth 6. The table does contain `ACTIVE`, which the backend does not have.

## Reproduced

A client whose only reservation is `FULFILLED` gets 0; a client with a `CANCELLED` one gets 6.

## Suggested fix

Add `FULFILLED` with a value agreed with the business (at least that of `CONFIRMED` seems reasonable) and remove `ACTIVE`.
