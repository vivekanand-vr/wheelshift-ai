# API reference

**Base URL:** `http://localhost:8000` · **Format:** JSON · **Swagger UI:** `/docs` (only when `ENV=development`)

## Authentication

Every path under `/api/ai` needs the header `X-API-Key: <API_KEY>`. The public paths are `/`, `/health` and `/openapi.json`, plus `/docs` and `/redoc` in development.

## Errors

| Status | When | Body |
|---|---|---|
| 401 | Header missing or empty | `{"detail": "Missing API key. Include X-API-Key header."}` |
| 403 | Key does not match | `{"detail": "Invalid API key."}` |
| 404 | Inquiry not found (single score only) | `{"detail": "Inquiry 999 not found."}` |
| 422 | Invalid parameter or body | `{"detail": [{"loc": ["query", "limit"], "msg": "…", "type": "…"}]}` |
| 500 | Database or engine error | `{"detail": "…"}` or `{"error": "Internal server error", "detail": "…"}` |

---

## Similar vehicles

| Endpoint | Engine | Possible `method` values |
|---|---|---|
| `GET /api/ai/vehicles/similar` | [Hybrid](HYBRID_RANKING.md) | `hybrid`, `content`, `collaborative` |
| `GET /api/ai/vehicles/similar/content` | [Content-based](CONTENT_BASED.md) | `content` |
| `GET /api/ai/vehicles/similar/collaborative` | [Collaborative](COLLABORATIVE_FILTERING.md) | `collaborative`, or `content` after fallback |

All three take the same query parameters:

| Parameter | Type | Required | Rules |
|---|---|---|---|
| `vehicleId` | integer | yes | Id in `cars` or `motorcycles` |
| `type` | string | yes | `car` or `motorcycle` |
| `limit` | integer | no | 1–50, default 10 |

```bash
curl -H "X-API-Key: $API_KEY" \
  "http://localhost:8000/api/ai/vehicles/similar?vehicleId=1&type=car&limit=1"
```

```json
{
  "sourceVehicleId": 1,
  "vehicleType": "car",
  "suggestions": [
    {
      "vehicleId": 6,
      "score": 0.8654,
      "reason": "same brand, similar price, same suv type, petrol fuel + 2 co-inquiries by similar clients",
      "details": { "make": "Hyundai", "model": "Creta", "year": 2022, "price": 1030000.0 }
    }
  ],
  "method": "hybrid",
  "cached": false
}
```

| Field | Meaning |
|---|---|
| `suggestions[].score` | 0–1, higher is more similar. Compare scores only within one response, because the scale depends on `method` |
| `suggestions[].reason` | Text for display. ` + ` separates attribute reasons from client-interest reasons |
| `method` | Which engine produced the result |
| `cached` | `true` when served from Redis |

An unknown vehicle returns 200 with an empty list ([014](../issues/014-unknown-vehicle-returns-200.md)). A cached result ignores a changed `limit` ([004](../issues/004-limit-missing-from-cache-key.md)).

---

## Lead scoring

### Score one inquiry

`POST /api/ai/leads/score`

```bash
curl -X POST -H "X-API-Key: $API_KEY" -H "Content-Type: application/json" \
  -d '{"inquiryId": 1}' http://localhost:8000/api/ai/leads/score
```

```json
{
  "inquiryId": 1,
  "clientId": 1,
  "score": 72,
  "priority": "Hot",
  "breakdown": {
    "purchasing_history": 15,
    "inquiry_type": 20,
    "reservation_status": 10,
    "inquiry_frequency": 10,
    "response_engagement": 10,
    "vehicle_price_band": 7
  },
  "cached": false,
  "scoredAt": "2026-12-22T04:30:57.893026Z"
}
```

`score` is the sum of `breakdown`; the signals are explained in [Lead scoring](LEAD_SCORING.md). The names inside `breakdown` use `snake_case`, unlike the rest of the API.

### Score a batch

`POST /api/ai/leads/score/batch` with 1 to 50 ids:

```json
{ "inquiryIds": [1, 2, 999] }
```

```json
{
  "results": [ { "inquiryId": 1, "score": 72, "priority": "Hot", "…": "same fields as above" } ],
  "totalScored": 2,
  "failedIds": [999]
}
```

The status is 200 even when some or all ids fail; check `failedIds`. Do not rely on the order of `results`, and send each id once ([021](../issues/021-batch-order-and-duplicates.md)).

---

## Service endpoints

- `GET /` — name, version and environment. Does not touch the dependencies.
- `GET /health` — 200 with `"status": "healthy"`, or 503 with `"status": "degraded"` when MySQL or Redis does not answer. `checks` shows which one is `down`.
