# API reference

**Base URL:** `http://localhost:8000` · **Format:** JSON · **Swagger UI:** `/docs` (only when `ENV=development`)

## Authentication

Every path under `/api/ai` needs the header `X-API-Key: <API_KEY>`. The public paths are `/` and `/health`, plus `/docs`, `/redoc` and `/openapi.json` when `ENV=development`.

## Errors

| Status | When | Body |
|---|---|---|
| 401 | Header missing or empty | `{"detail": "Missing API key. Include X-API-Key header."}` |
| 403 | Key does not match | `{"detail": "Invalid API key."}` |
| 404 | Inquiry not found (single score), or vehicle not found (similar vehicles, inventory health) | `{"detail": "Inquiry 999 not found."}` |
| 409 | Vehicle is sold or exported (inventory health) | `{"detail": "Car 30 is not in stock (SOLD)."}` |
| 422 | Invalid parameter or body | `{"detail": [{"loc": ["query", "limit"], "msg": "…", "type": "…"}]}` |
| 500 | Database or engine error | `{"error": "Internal server error", "detail": "An error occurred"}`. In development, `detail` contains the error |
| 503 | Redis not available (cache endpoints only) | `{"detail": "Cache is not available."}` |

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

Only vehicles with status `AVAILABLE` are suggested. An empty list means that there is no similar vehicle; an unknown `vehicleId` returns 404.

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

The status is 200 even when some or all ids fail; check `failedIds`. `results` are sorted by score, highest first, then by id. Repeated ids are scored once.

---

## Inventory health

See [Inventory health](INVENTORY_HEALTH.md) for how labels and actions are chosen.

### One vehicle

`GET /api/ai/inventory/health/{vehicleId}?type=car` (`type` is required: `car` or `motorcycle`)

```bash
curl -H "X-API-Key: $API_KEY" "http://localhost:8000/api/ai/inventory/health/1?type=car"
```

```json
{
  "vehicleId": 1,
  "vehicleType": "car",
  "make": "Hyundai",
  "model": "Creta",
  "year": 2021,
  "status": "AVAILABLE",
  "healthLabel": "STALE",
  "healthScore": 0,
  "breakdown": { "age": 0, "demand": 0, "price": 0 },
  "daysInInventory": 120,
  "recentInquiries": 0,
  "sellingPrice": 1250000.0,
  "marketPrice": 1000000.0,
  "marketBasis": "SALES",
  "marketPositionDelta": 25.0,
  "urgency": "HIGH",
  "suggestedAction": "Consider a price reduction of about 20% to match similar vehicles"
}
```

`marketPrice`, `marketBasis` and `marketPositionDelta` are `null` when there are too few similar vehicles. `sellingPrice` is `null` when none is set.

### Whole inventory

`GET /api/ai/inventory/health?type=car` returns vehicles with the lowest score first.

| Parameter | Type | Required | Rules |
|---|---|---|---|
| `type` | string | yes | `car` or `motorcycle` |
| `label` | string | no | Only `HEALTHY`, `AT_RISK` or `STALE` |
| `limit` | integer | no | 1–100, default 20 |
| `offset` | integer | no | Results to skip, default 0 |

```json
{
  "vehicleType": "car",
  "summary": { "total": 42, "healthy": 25, "atRisk": 11, "stale": 6 },
  "totalMatching": 42,
  "vehicles": [ { "vehicleId": 1, "healthLabel": "STALE", "…": "same fields as above" } ]
}
```

`summary` always covers the whole inventory. `totalMatching` counts the vehicles that match `label`; use it for paging.

---

## Cache

The backend can call these after a change, so that the next request is computed again. Both return 204 without a body, also when nothing was cached.

| Endpoint | Call after changing | Without the call |
|---|---|---|
| `DELETE /api/ai/cache/vehicles/{vehicleId}?type=car` | Price, model or other attributes of a vehicle | Its own suggestions can be up to 30 minutes old (24 hours for the collaborative endpoint) |
| `DELETE /api/ai/cache/inquiries/{inquiryId}` | An inquiry, or the client's reservations | The score can be up to 15 minutes old |

Selling a vehicle or changing its price needs no call for the lists of *other* vehicles: status, price and year of suggested vehicles are read from the database every time.

---

## Service endpoints

- `GET /` — name, version and environment. Does not touch the dependencies.
- `GET /health` — 200 with `"status": "healthy"`, or 503 with `"status": "degraded"` when MySQL or Redis does not answer. `checks` shows which one is `down`.
