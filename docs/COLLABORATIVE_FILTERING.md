# Collaborative filtering

Recommends vehicles by shared interest: *clients who inquired about X also inquired about Y*. It does not look at vehicle attributes.

**Source:** `app/services/collaborative_similarity.py`

![Collaborative filtering](images/collaborative-flow.png)

## Minimum data

With little data the results would be random, so the engine runs only when `ENABLE_COLLABORATIVE_FILTERING` is true and, for the requested vehicle type, there are at least 50 inquiries (`MIN_INTERACTIONS_THRESHOLD`) from at least 10 clients (`MIN_CLIENTS_THRESHOLD`).

Otherwise the endpoint returns content-based results with `method: "content"`. The same happens when nobody inquired about the source vehicle, or when its clients inquired about nothing else.

## Score

```
                      co_views(X, Y)
score = ───────────────────────────────────────────
        clients(X) + inquiries(Y) − co_views(X, Y)
```

| Term | Meaning |
|---|---|
| `co_views(X, Y)` | Clients who inquired about both |
| `clients(X)` | Clients who inquired about the source |
| `inquiries(Y)` | All inquiries about the candidate; repeated inquiries by one client count each time |

This is close to the Jaccard index. Dividing by the candidate's popularity prevents a vehicle that everyone asks about from winning every time.

### Example

![Worked example](images/collaborative-example.png)

B and C both share two clients with A. C ranks higher because it has fewer other inquiries, so the overlap says more about it.

## Result

`SOLD` vehicles are removed, and the reason reads `2 co-inquiries by similar clients`. Results are cached for 24 hours, because inquiry patterns change slowly.

## Limitations

- A vehicle sold after the result was cached can still appear ([019](../issues/019-cache-invalidation-gaps.md)).
- The status filter runs after the best `limit × 2` are chosen, so fewer than `limit` results are possible ([013](../issues/013-unavailable-vehicles-recommended.md)).
- Cars and motorcycles are never mixed.
