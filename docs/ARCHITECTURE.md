# Architecture

![System architecture](images/system-architecture.png)

The service is a stateless FastAPI application. It owns no data: MySQL belongs to the backend, and everything in Redis can be recomputed.

| Layer | Files | Responsibility |
|---|---|---|
| HTTP | `app/main.py`, `app/api/v1/` | Routes, validation, cache lookup, response format |
| Security | `app/security.py` | Compares `X-API-Key` with `API_KEY` in constant time |
| Engines | `app/services/` | Similarity, lead scoring and inventory health logic |
| Data access | `app/models/`, `app/utils/db.py` | Read-only models; connection pool of 5, plus 5 overflow |
| Cache | `app/utils/cache.py` | JSON values in Redis with a time limit per type |
| Support | `app/config.py`, `app/utils/logger.py` | Settings and JSON logs to standard output |

## Request flow

![Life of a protected request](images/request-lifecycle.png)

- The API key is checked before the parameters, so an unauthenticated caller learns nothing about the parameters.
- Requests run in a pool of 40 threads per process, so a slow one does not block the others. Each handler closes its database session before it returns; keep this in new handlers, otherwise finished requests can hold all 10 connections while they wait for a thread.
- **If Redis is down**, requests still work: errors are logged and the result is computed.
- **If MySQL is down**, cached results are still served; everything else returns 500.
- At startup, failed connection checks only log a warning. The service starts anyway and `/health` returns 503 until both dependencies answer.

## Data model

The service reads eight tables of `wheelshift_db`. The backend's Flyway migrations own the schema, so **a renamed column there breaks the models here**.

![Tables the AI service reads](images/data-model.png)

The models map more columns than the engines use; the diagram shows only the ones that matter.

## Caching

![Redis cache keys](images/caching-strategy.png)

| Key | Lifetime | Setting |
|---|---|---|
| `similarity:hybrid:{type}:{id}:v3` | 30 min | `CACHE_TTL_ONDEMAND` |
| `similarity:content:{type}:{id}:v3` | 30 min | `CACHE_TTL_ONDEMAND` |
| `similarity:collaborative:{type}:{id}:v3` | 24 h | `CACHE_TTL_PRECOMPUTED` |
| `lead_score:inquiry:{id}:v3` | 15 min | `CACHE_TTL_LEAD_SCORE` |

Entries expire by time, or when the backend calls a [cache endpoint](API_REFERENCE.md#cache). Things to know:

- Similarity entries always hold up to 50 suggestions, and each response is cut to its `limit`.
- On every hit, one query updates price and year, and removes vehicles that are no longer `AVAILABLE`. The scores and reasons stay as they were until the entry expires.
- Empty similarity results are not cached.
- Inventory health is not cached.
- Increase `CACHE_VERSION` or `LEAD_SCORE_VERSION` in `app/utils/cache.py` when the stored format or the scoring rules change. Old entries are then ignored.

To clear this service's cache by hand (DB 1 is used only by this service):

```bash
docker exec wheelshift-redis redis-cli -n 1 FLUSHDB
```

## Deployment

![Local Docker deployment](images/deployment.png)

`docker-compose.yml` starts only this service and joins the network created by the backend's compose file, so **the backend stack must be started first**. Inside the network the service is reachable as `http://wheelshift-ai:8000`.

The compose file is meant for development: it mounts `./app` and restarts the service when a file changes. Settings come from `.env`; Compose replaces only the MySQL and Redis addresses.

**Production.** Run the image without the compose file and pass the settings as environment variables. It runs as a non-root user with `ENV=production`, which disables the API docs and hides error details. Set `WEB_CONCURRENCY` for more than one process. Do not expose the port to the internet, because only the backend needs it.

**Dependencies.** `requirements.in` lists the direct dependencies, `requirements.txt` the exact versions of all packages. After a change to the first, regenerate the second with the command in its header.
