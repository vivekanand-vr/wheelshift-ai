# Hybrid ranking

`GET /api/ai/vehicles/similar` combines the [content-based](CONTENT_BASED.md) and [collaborative](COLLABORATIVE_FILTERING.md) engines. It is the endpoint the backend uses.

**Source:** `app/services/hybrid_ranker.py`

![Hybrid ranking](images/hybrid-ranking.png)

## Score

```
hybrid = CONTENT_BASED_WEIGHT × content + COLLABORATIVE_WEIGHT × collaborative
       = 0.6 × content + 0.4 × collaborative
```

A vehicle found by only one engine gets 0 for the other. The service always ranks the best 50 vehicles and returns the first `limit` of them. Each engine is asked for 100 results, so a vehicle ranked just outside the top in one engine can still win through the other.

### Example

| Vehicle | Content | Collaborative | Hybrid | Rank |
|---|---|---|---|---|
| B | 0.82 | 0.50 | **0.692** | 1 |
| C | 0.75 | 0.40 | **0.610** | 2 |
| A | 0.90 | – | **0.540** | 3 |
| D | 0.60 | – | **0.360** | 4 |
| E | – | 0.35 | **0.140** | 5 |

A is the best content match, but B and C move ahead because clients were interested in them too.

## When one engine has no results

| Content | Collaborative | Result | `method` |
|---|---|---|---|
| yes | yes | Merged as above | `hybrid` |
| yes | no | Content scores, not multiplied by 0.6 | `content` |
| no | yes | Collaborative scores, not multiplied by 0.4 | `collaborative` |
| no | no | Empty list | `hybrid` |

On a new installation almost all results are `content`, because collaborative filtering needs at least 50 inquiries from 10 clients per vehicle type.

## Reason text

Reasons from both engines are joined with ` + `, for example `same brand, similar price + 3 co-inquiries by similar clients`.

## Limitations

- The first request for a vehicle is slow with many candidates ([012](../issues/012-one-query-per-candidate.md)). Repeated requests are served from the cache for 30 minutes.
- Content scores are usually above 0.9 and collaborative scores much lower, so the content engine has more influence than 60 % ([007](../issues/007-content-similarity-does-not-rank-well.md)).
