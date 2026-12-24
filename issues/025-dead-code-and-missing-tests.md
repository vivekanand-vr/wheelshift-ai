# 025 — Unused settings and code, and missing tests

| Severity | Area | Status | Location |
|---|---|---|---|
| Low | Maintenance | Open | several |

## Problem

- **Unused settings:** `DEFAULT_SIMILARITY_LIMIT`, `TOP_VEHICLES_PRECOMPUTE`, `WEIGHT_TEXT_SIMILARITY` and all `CELERY_*`.
- **Unused code:** the TF-IDF and scaler fields in `FeatureEngineer`, the `Sale` model, `HealthCheckSchema` and `set_precomputed_similarity`.
- **Wrong comment:** `app/config.py:80-81` says auth is skipped in development when `API_KEY` is unset. In fact the key is required and the service does not start without it.
- **Deprecated import:** `declarative_base` comes from `sqlalchemy.ext.declarative`.
- **Tests:** the 56 unit tests cover lead signals and normalisation only. There are none for the API, authentication, caching, hybrid merging or collaborative filtering, which is where most issues in this folder are.
- `set_mysql_pragma` is registered on every SQLAlchemy engine, so tests cannot use SQLite without removing it.

## Suggested fix

Delete what is unused, correct the comment, and add API tests with `TestClient`, SQLite and `fakeredis`.
