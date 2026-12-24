# 025 — Unused settings and code, and missing tests

| Severity | Area | Status | Location |
|---|---|---|---|
| Low | Maintenance | Open | several |

## Problem

- **Unused settings:** `DEFAULT_SIMILARITY_LIMIT`, `TOP_VEHICLES_PRECOMPUTE`, `WEIGHT_TEXT_SIMILARITY` and all `CELERY_*`.
- **Unused code:** the TF-IDF and scaler fields in `FeatureEngineer`, `HealthCheckSchema` and `set_precomputed_similarity`.
- **Wrong comment:** `app/config.py:94-95` says auth is skipped in development when `API_KEY` is unset. In fact the key is required and the service does not start without it.
- **Deprecated import:** `declarative_base` comes from `sqlalchemy.ext.declarative`.
- **Tests:** `tests/test_api.py` covers the similarity cache, inventory health and part of lead scoring. Still missing: hybrid merging, the collaborative scores, batch lead scoring, `/health` and most authentication cases.
- `set_mysql_pragma` is registered on every SQLAlchemy engine, so `tests/test_api.py` has to remove it to use SQLite.

## Suggested fix

Delete what is unused, correct the comment, and add the missing tests to `tests/test_api.py`.
