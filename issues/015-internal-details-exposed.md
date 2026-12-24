# 015 — Internal details are exposed outside development

| Severity | Area | Status | Location |
|---|---|---|---|
| Medium | Security | Open | `app/api/v1/similarity.py`, in each `except Exception` block; `app/main.py:50-67, 101-121` |

## Problem

- The three similarity handlers put `str(e)` in the 500 response in every environment. This bypasses the global handler, which hides details in production.
- `/openapi.json` stays public in production although `/docs` and `/redoc` are disabled.
- `/health` is public and returns the MySQL and Redis host names and ports.
- In development, CORS reflects any origin with credentials allowed. The service is only called server to server, so CORS is not needed.

## Reproduced

With `ENV=production`, a simulated database error returned `{"detail":"Error computing similarity: (1045, \"Access denied for user 'wheelshift_ai'@'10.0.0.5'\")"}`, and `/openapi.json` returned 200.

## Suggested fix

Remove the `try/except` wrappers or return a fixed message, set `openapi_url=None` outside development, drop host and port from `/health`, and remove the CORS middleware.
