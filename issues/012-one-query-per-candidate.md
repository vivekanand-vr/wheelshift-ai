# 012 — One query per candidate or per lead (N+1)

| Severity | Area | Status | Location |
|---|---|---|---|
| Medium | Performance | Open | `app/services/content_similarity.py:72-87, 152-167`; `app/services/lead_scoring.py:149-159` |

## Problem

- **Similarity:** candidates are loaded in one query, then each one is fetched again for its features, with a Redis read and write each.
- **Batch lead scoring:** inquiries and clients are bulk-loaded, but reservations, inquiry frequency and vehicle price are queried per inquiry. The endpoint description says N+1 is avoided.
- The candidate query has `LIMIT 500` without `ORDER BY`, so in a price band with more than 500 vehicles an arbitrary subset is compared.

## Measured

| Request | SQL queries |
|---|---|
| Hybrid, 499 candidates, cold | 510 |
| Same, features cached | 4 |
| Lead batch of 50, cold | 152 |

## Suggested fix

Load candidates with `joinedload(Car.car_model)` and extract features from the loaded rows. For lead batches, use grouped queries on `client_id IN (…)` and on the vehicle ids. Order candidates by closeness to the source price.
