# Architecture

![System architecture](images/system-architecture.png)

The service is a stateless FastAPI application. It owns no data: MySQL belongs to the backend, and everything in Redis can be recomputed.

| Layer | Files | Responsibility |
|---|---|---|
| HTTP | `app/main.py`, `app/api/v1/` | Routes, validation, cache lookup, response format |
| Security | `app/security.py` | Compares `X-API-Key` with `API_KEY` in constant time |
| Engines | `app/services/` | Similarity and lead scoring logic |
| Data access | `app/models/`, `app/utils/db.py` | Read-only models; connection pool of 5, plus 5 overflow |
| Cache | `app/utils/cache.py` | JSON values in Redis with a time limit per type |
| Support | `app/config.py`, `app/utils/logger.py` | Settings and JSON logs to standard output |

## Request flow

![Life of a protected request](images/request-lifecycle.png)

- The API key is checked before the parameters, so an unauthenticated caller learns nothing about the parameters.
- **If Redis is down**, requests still work: errors are logged and the result is computed.
- **If MySQL is down**, cached results are still served; everything else returns 500.
- At startup, failed connection checks only log a warning. The service starts anyway and `/health` returns 503 until both dependencies answer.

## Data model

The service reads seven tables of `wheelshift_db`. The backend's Flyway migrations own the schema, so **a renamed column there breaks the models here**.

![Tables the AI service reads](images/data-model.png)

The models map more columns than the engines use; the diagram shows only the ones that matter. The `Sale` model exists but is not used.

## Caching

![Redis cache keys](images/caching-strategy.png)

| Key | Lifetime | Setting |
|---|---|---|
| `similarity:{type}:{id}:v1` | 30 min | `CACHE_TTL_ONDEMAND` |
| `similarity:collaborative:{type}:{id}:v1` | 24 h | `CACHE_TTL_PRECOMPUTED` |
| `similarity:precomputed:{type}:{id}:v1` | 24 h | `CACHE_TTL_PRECOMPUTED` |
| `features:{type}:{id}:v1` | 1 h | `FEATURE_VECTOR_CACHE_TTL` |
| `lead_score:inquiry:{id}:v1` | 15 min | `CACHE_TTL_LEAD_SCORE` |

Entries expire only by time; nothing removes them when data changes. Things to know:

- The hybrid endpoint writes a cache entry but never reads it, and no job fills the precomputed key ([003](../issues/003-hybrid-results-never-served-from-cache.md)).
- `limit` is not part of the key ([004](../issues/004-limit-missing-from-cache-key.md)).
- A sold vehicle can stay in cached lists until they expire ([019](../issues/019-cache-invalidation-gaps.md)).

To clear this service's cache by hand (DB 1 is used only by this service):

```bash
docker exec wheelshift-redis redis-cli -n 1 FLUSHDB
```

## Deployment

![Local Docker deployment](images/deployment.png)

`docker-compose.yml` starts only this service and joins the network created by the backend's compose file, so **the backend stack must be started first**. Inside the network the service is reachable as `http://wheelshift-ai:8000`.

The image and compose file are meant for development. For production, see [009](../issues/009-docker-healthcheck-always-fails.md), [010](../issues/010-compose-ignores-most-settings.md), [015](../issues/015-internal-details-exposed.md) and [017](../issues/017-image-runs-in-development-mode.md).
