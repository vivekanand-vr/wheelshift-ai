# 010 — Most `.env` settings never reach the container

| Severity | Area | Status | Location |
|---|---|---|---|
| High | Deployment | Open | `docker-compose.yml:12-23` |

## Problem

Compose uses `.env` only to fill in `${…}` placeholders. The file is excluded from the image, is not mounted, and there is no `env_file`. Only the variables listed under `environment` are passed.
These are silently ignored under Docker: `REDIS_PASSWORD`, all `WEIGHT_*`, `CONTENT_BASED_WEIGHT`, `COLLABORATIVE_WEIGHT`, `PRICE_BAND_PERCENTAGE`, `ENABLE_COLLABORATIVE_FILTERING`, `MIN_*`, all cache TTLs and all `LS_*`. `ENV` and `LOG_LEVEL` are fixed to `development` and `INFO`.

## Evidence

By inspection of the compose file and `.dockerignore`.

## Suggested fix

Add `env_file: .env` and keep only the Docker-specific overrides (`DB_HOST`, `DB_PORT`, `REDIS_HOST`, `REDIS_PORT`) under `environment`.
