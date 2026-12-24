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

**Not connected yet:** the backend does not call the [cache endpoints](API_REFERENCE.md#cache) and has no endpoint for [inventory health](INVENTORY_HEALTH.md). When that one is added, apply the user's location scope there, because this service returns vehicles from all locations.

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

The backend's `docker-compose-dev.yml` sets the second address for `ws-pro` and takes `AI_SERVICE_API_KEY` from the backend's `.env` or the shell. For the third case, change the address there.

## When this service fails

The backend turns every failure (timeout, 4xx, 5xx, connection refused) into a normal 200 response with `similaritiesAvailable: false` or `aiAvailable: false`. Users see no error, so **a wrong key or URL looks the same as "no data"**. Check the backend log for `AI service returned …` or `AI service unavailable …`.

| Symptom | Likely cause | Check |
|---|---|---|
| Always unavailable, log shows 403 | Keys differ | Compare `API_KEY` with `AI_SERVICE_API_KEY` |
| Always unavailable, connection refused | Wrong base URL | The table above |
| Unavailable now and then, timeouts | Database slow or overloaded | Response times in the log, MySQL load |
| `similaritiesAvailable: false`, no log entry | No similar vehicle in the price band | Call `/api/ai/vehicles/similar` directly |

## Contract to keep stable

The backend maps responses to the records in `com.wheelshiftpro.dto.ai` and ignores unknown fields. Adding a field is safe; renaming or removing one is not. This service in turn depends on the backend's table and column names and on its enum values, such as reservation statuses.
