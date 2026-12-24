# 011 — In full Docker mode the backend never reaches this service

| Severity | Area | Status | Location |
|---|---|---|---|
| High | Integration | Open | wheelshift-backend: `docker-compose-dev.yml` (service `ws-pro`) |

## Problem

The backend's `ws-pro` container does not set `AI_SERVICE_BASE_URL`, so it uses the default `http://localhost:8000`. Inside the container that is the backend itself. Every call fails and the backend silently returns `aiAvailable: false` / `similaritiesAvailable: false`.
The API keys also differ by default: this repository's `.env.example` and the backend's built-in default are not the same value. That gives 403 on every call, hidden by the same fallback.

## Evidence

By inspection: no `AI_SERVICE_*` variable appears in either backend compose file.

## Suggested fix

In the backend's compose file, add to `ws-pro`:

```yaml
AI_SERVICE_BASE_URL: http://wheelshift-ai:8000
AI_SERVICE_API_KEY: ${AI_SERVICE_API_KEY}
```

Also remove the default API key committed in the backend's `application.properties`, which its own HANDOVER.md already flags.
