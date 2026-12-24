# Configuration

Settings are read from environment variables, then from a `.env` file in the working directory, then from the defaults in `app/config.py`. They are read once at startup, so restart after a change.

> **Docker:** only the variables marked 🐳 reach the container with the current `docker-compose.yml`. The others are ignored there until [010](../issues/010-compose-ignores-most-settings.md) is fixed.

## Required

| Variable | Purpose |
|---|---|
| `API_KEY` 🐳 | Shared secret for `X-API-Key`. Must equal the backend's `AI_SERVICE_API_KEY` |
| `DB_PASSWORD` 🐳 | Password of the read-only MySQL user. Letters and digits only ([016](../issues/016-passwords-not-url-encoded.md)) |

The service does not start if either is missing.

## Connections

| Variable | Default | Notes |
|---|---|---|
| `DB_HOST` / `DB_PORT` | `localhost` / `3307` | Compose sets `mysql` / `3306` |
| `DB_USER` 🐳 | `wheelshift_ai` | |
| `DB_NAME` 🐳 | `wheelshift_db` | |
| `REDIS_HOST` / `REDIS_PORT` | `localhost` / `6379` | Compose sets `redis` / `6379` |
| `REDIS_DB` 🐳 | `1` | The backend uses 0 |
| `REDIS_PASSWORD` | empty | |

## Runtime

| Variable | Default | Notes |
|---|---|---|
| `ENV` | `development` | Any other value disables `/docs`, `/redoc` and open CORS. Compose fixes it to `development` |
| `LOG_LEVEL` | `INFO` | Compose fixes it to `INFO` |
| `LOG_FORMAT` | `json` | Any other value gives plain text |

## Similarity

| Variable | Default | Effect |
|---|---|---|
| `PRICE_BAND_PERCENTAGE` | `0.15` | Candidates must cost within ± this share of the source price |
| `WEIGHT_PRICE` | `0.25` | Weight in the [feature vector](CONTENT_BASED.md#feature-vector) |
| `WEIGHT_BRAND` | `0.20` | Currently applied to transmission ([007](../issues/007-content-similarity-does-not-rank-well.md)) |
| `WEIGHT_BODY_TYPE` | `0.15` | |
| `WEIGHT_YEAR` | `0.15` | |
| `WEIGHT_MILEAGE` | `0.10` | |
| `WEIGHT_FUEL_TYPE` | `0.10` | |
| `CONTENT_BASED_WEIGHT` | `0.6` | Share of the content score in the hybrid score |
| `COLLABORATIVE_WEIGHT` | `0.4` | Share of the collaborative score. Keep the two at a total of 1.0 |
| `ENABLE_COLLABORATIVE_FILTERING` | `true` | `false` gives content-only results |
| `MIN_INTERACTIONS_THRESHOLD` | `50` | Inquiries needed, per vehicle type, before collaborative filtering is used |
| `MIN_CLIENTS_THRESHOLD` | `10` | Distinct clients needed, per vehicle type |

## Lead scoring

These variables are not in `.env.example` yet.

| Variable | Default | Effect |
|---|---|---|
| `LS_HOT_THRESHOLD` | `70` | Lowest score labelled Hot |
| `LS_WARM_THRESHOLD` | `40` | Lowest score labelled Warm |
| `LS_FREQUENCY_WINDOW_DAYS` | `90` | Period for the inquiry-frequency signal |
| `LS_WEIGHT_PURCHASE_HISTORY` | `30` | Points for the top tier only |
| `LS_WEIGHT_INQUIRY_FREQUENCY` | `15` | Points for the top tier only |
| `LS_WEIGHT_PRICE_BAND` | `10` | Points for the top tier only |

Do not raise an `LS_WEIGHT_*` value above its default: the endpoint then returns 500 ([018](../issues/018-lead-weights-not-configurable.md)).

## Inventory health

See [Inventory health](INVENTORY_HEALTH.md) for the points.

| Variable | Default | Effect |
|---|---|---|
| `IH_FRESH_DAYS` / `IH_AGING_DAYS` / `IH_STALE_DAYS` | `30` / `60` / `90` | Steps of the age signal. Keep them in ascending order |
| `IH_HEALTHY_THRESHOLD` | `60` | Lowest score labelled HEALTHY |
| `IH_AT_RISK_THRESHOLD` | `35` | Lowest score labelled AT_RISK |
| `IH_DEMAND_WINDOW_DAYS` | `30` | Period in which inquiries count as recent |
| `IH_SALES_WINDOW_DAYS` | `365` | Period of sales used for the market price |
| `IH_MIN_COMPARABLES` | `3` | Similar vehicles needed for a market price |

## Cache lifetimes (seconds)

| Variable | Default | Applies to |
|---|---|---|
| `CACHE_TTL_ONDEMAND` | `1800` | Content and hybrid results |
| `CACHE_TTL_PRECOMPUTED` | `86400` | Collaborative results |
| `FEATURE_VECTOR_CACHE_TTL` | `3600` | Vehicle features |
| `CACHE_TTL_LEAD_SCORE` | `900` | Lead scores |

## No effect

These exist but nothing reads them: `DEFAULT_SIMILARITY_LIMIT`, `TOP_VEHICLES_PRECOMPUTE`, `WEIGHT_TEXT_SIMILARITY`, `LS_WEIGHT_INQUIRY_TYPE`, `LS_WEIGHT_RESERVATION`, `LS_WEIGHT_RESPONSE_ENGAGE` and all `CELERY_*`.
