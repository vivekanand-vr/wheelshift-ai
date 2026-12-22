# WheelShift AI Service

> Python / FastAPI microservice that gives WheelShift Pro three features: **similar-vehicle
> recommendations**, **lead scoring** and **inventory health**. It reads the backend's MySQL database (read-only),
> caches results in Redis, and is called only by the Spring Boot backend.

![System architecture](docs/images/system-architecture.png)

| Feature | What it does | How |
|---|---|---|
| Similar vehicles | Suggests alternatives to a car or motorcycle | 60 % attribute similarity + 40 % shared client interest |
| Lead scoring | Rates an inquiry 0–100 and labels it Hot, Warm or Cold | Six weighted signals from client, inquiry, reservation and vehicle data |
| Inventory health | Labels each vehicle in stock Healthy, At risk or Stale, and suggests an action | Days in stock, recent inquiries and price against similar vehicles |

All are rule- and statistics-based: there is no trained model and nothing to retrain. If this service is down, the backend keeps working and returns empty recommendations and scores.

---

## Quick start

**You need:** Docker Desktop, and the WheelShift backend stack running, because it provides MySQL, Redis and the Docker network:

```bash
# in the wheelshift-backend repository
docker-compose -f docker-compose-dev.yml up -d
```

**1. Create the read-only database user**

```bash
docker exec -it wheelshift-mysql mysql -u root -proot
```

```sql
CREATE USER 'wheelshift_ai'@'%' IDENTIFIED BY '<choose-a-password>';
GRANT SELECT ON wheelshift_db.* TO 'wheelshift_ai'@'%';
```

Use letters and digits only ([issue 016](issues/016-passwords-not-url-encoded.md)).

**2. Configure**

```bash
cp .env.example .env        # Windows cmd: copy .env.example .env
```

Set two values in `.env`:

| Variable | Value |
|---|---|
| `DB_PASSWORD` | The password from step 1 |
| `API_KEY` | A shared secret. It must equal `AI_SERVICE_API_KEY` in the backend. Generate one with `python -c "import secrets; print(secrets.token_hex(32))"` |

**3. Run**

```bash
docker-compose up --build
```

**4. Check**

```bash
curl http://localhost:8000/health
curl -H "X-API-Key: <your API_KEY>" "http://localhost:8000/api/ai/vehicles/similar?vehicleId=1&type=car&limit=5"
```

| What | URL |
|---|---|
| API | http://localhost:8000/api/ai |
| Swagger UI (development only) | http://localhost:8000/docs |
| Health | http://localhost:8000/health |

<details>
<summary>Run without Docker</summary>

Requires Python 3.11+. The defaults in `.env.example` already point to the ports that the backend stack publishes (MySQL 3307, Redis 6379).

```bash
python -m venv .venv
.venv\Scripts\activate          # Linux / macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
python run.py                   # port 8000, auto-reload
```

</details>

---

## API at a glance

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/ai/vehicles/similar` | Hybrid similarity (the one the backend uses) |
| `GET` | `/api/ai/vehicles/similar/content` | Attribute similarity only |
| `GET` | `/api/ai/vehicles/similar/collaborative` | Client-interest similarity, with fallback to content |
| `POST` | `/api/ai/leads/score` | Score one inquiry |
| `POST` | `/api/ai/leads/score/batch` | Score up to 50 inquiries |
| `GET` | `/api/ai/inventory/health` | Health of the whole inventory, worst first |
| `GET` | `/api/ai/inventory/health/{vehicleId}` | Health of one vehicle |
| `GET` | `/` · `/health` | Service info · dependency health (public) |

Everything under `/api/ai` requires the `X-API-Key` header. See the [API reference](docs/API_REFERENCE.md) for parameters, examples and errors.

---

## Documentation

| Document | Read it to |
|---|---|
| [Architecture](docs/ARCHITECTURE.md) | Understand the components, request flow, data and caching |
| [API reference](docs/API_REFERENCE.md) | Call the service |
| [Configuration](docs/CONFIGURATION.md) | Find an environment variable and its effect |
| [Backend integration](docs/BACKEND_INTEGRATION.md) | Connect it to the Spring Boot backend, or debug the connection |
| [Hybrid ranking](docs/HYBRID_RANKING.md) · [Content-based](docs/CONTENT_BASED.md) · [Collaborative](docs/COLLABORATIVE_FILTERING.md) | See how recommendations are ranked |
| [Lead scoring](docs/LEAD_SCORING.md) | See how a score is built |
| [Inventory health](docs/INVENTORY_HEALTH.md) | See how a vehicle is labelled |
| [Postman](postman/README.md) | Test the API by hand or with Newman |
| [Known issues](issues/README.md) | See open bugs and suggested fixes |

> **Before deploying,** read the [known issues](issues/README.md). Five are rated high, including one that stops a Dockerised backend from reaching this service (011).

---

## Project structure

```
app/
├── main.py            FastAPI app, public routes, router registration
├── config.py          Settings, loaded from environment variables / .env
├── security.py        X-API-Key check
├── api/v1/            HTTP endpoints: similarity.py, lead_scoring.py,
│                      inventory_health.py
├── services/          Engines: feature_engineering, content_similarity,
│                      collaborative_similarity, hybrid_ranker, lead_scoring,
│                      inventory_health
├── models/            Read-only SQLAlchemy models of the backend's tables
├── schemas/           Response schemas
└── utils/             Database session, Redis cache, JSON logging
docs/                  Documentation and diagrams (sources in docs/images/src)
issues/                Known issues, one file each
postman/               Collections and environments
tests/                 Unit and API tests
```

## Tests

```bash
pytest tests/ -v
```

The 89 tests cover the scoring rules, feature normalisation, and the HTTP API with an in-memory database and Redis, so nothing needs to be running. The [Postman collections](postman/README.md) check the HTTP API against a running service.

## Tech stack

Python 3.11 · FastAPI · Pydantic 2 · SQLAlchemy 2 + PyMySQL · Redis · scikit-learn · Docker

## License

Proprietary — WheelShift Pro © 2026
