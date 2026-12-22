# Backend integration

The Spring Boot backend is the only intended caller. Users never reach this service directly: the backend checks permissions and data scope, calls it with the shared key, and adds names, images and prices to the ids it gets back.

![Backend integration](images/backend-integration.png)

## Endpoint mapping

| Backend endpoint (user-facing) | AI service endpoint | Backend timeout |
|---|---|---|
| `GET /api/v1/recommendations/cars/{id}/similar` | `GET /api/ai/vehicles/similar?type=car` | 3 s |
| `GET /api/v1/recommendations/motorcycles/{id}/similar` | `GET /api/ai/vehicles/similar?type=motorcycle` | 3 s |
| `GET /api/v1/lead-scoring/inquiries/{id}` | `POST /api/ai/leads/score` | 3 s |
| `POST /api/v1/lead-scoring/inquiries/batch` | `POST /api/ai/leads/score/batch` | 5 s |

The backend limits recommendations to 20 per request (default 5) and removes vehicles outside the user's location scope. In a batch, inquiries the user may not see are not sent to this service and are reported in `failedIds`.

## Backend settings

| Backend variable | Default | Set it to |
|---|---|---|
| `AI_SERVICE_BASE_URL` | `http://localhost:8000` | See below |
| `AI_SERVICE_API_KEY` | A development key | The same value as `API_KEY` in this service |
| `AI_SERVICE_ENABLED` | `true` | `false` to switch both features off |

| Backend runs | AI service runs | `AI_SERVICE_BASE_URL` |
|---|---|---|
| In the IDE / terminal | Docker or local | `http://localhost:8000` |
| In Docker | In Docker | `http://wheelshift-ai:8000` |
| In Docker | Locally on the host | `http://host.docker.internal:8000` |

The backend's compose file does not set these variables, so the Docker cases need a change there ([011](../issues/011-backend-container-cannot-reach-ai-service.md)).

## When this service fails

The backend turns every failure (timeout, 4xx, 5xx, connection refused) into a normal 200 response with `similaritiesAvailable: false` or `aiAvailable: false`. Users see no error, so **a wrong key or URL looks the same as "no data"**. Check the backend log for `AI service returned …` or `AI service unavailable …`.

| Symptom | Likely cause | Check |
|---|---|---|
| Always unavailable, log shows 403 | Keys differ | Compare `API_KEY` with `AI_SERVICE_API_KEY` |
| Always unavailable, connection refused | Wrong base URL | The table above |
| Unavailable now and then, timeouts | Slow uncached requests | [003](../issues/003-hybrid-results-never-served-from-cache.md), [008](../issues/008-blocking-io-in-async-handlers.md), [012](../issues/012-one-query-per-candidate.md) |
| Unavailable for certain vehicles, 500 | Data triggers a bug | [001](../issues/001-null-body-type-crashes-similarity.md), [002](../issues/002-score-above-one-returns-500.md) |
| `similaritiesAvailable: false`, no log entry | No similar vehicle in the price band | Call `/api/ai/vehicles/similar` directly |

## Contract to keep stable

The backend maps responses to the records in `com.wheelshiftpro.dto.ai` and ignores unknown fields. Adding a field is safe; renaming or removing one is not. This service in turn depends on the backend's table and column names and on its enum values, such as reservation statuses.
