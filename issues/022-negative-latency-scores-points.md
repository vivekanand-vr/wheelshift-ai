# 022 — A response dated before the inquiry earns points

| Severity | Area | Status | Location |
|---|---|---|---|
| Low | Lead scoring | Open | `app/services/lead_scoring.py:269-273` |

## Problem

The second condition is `hours_elapsed < 24` without a lower bound, so negative values pass and add 3 points. Bad or imported data is rewarded instead of ignored.

## Reproduced

A response dated 5 days before the inquiry scores 3.

## Suggested fix

Use `elif 2 <= hours_elapsed < 24`.
