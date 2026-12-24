"""API tests: the real app on in-memory SQLite and fakeredis"""
import asyncio
import inspect
from datetime import datetime, timedelta, timezone

import fakeredis
import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import QueuePool, StaticPool

from app.main import app
from app.models.lead_models import Client, Reservation, Sale
from app.models.vehicle_models import Car, CarModel, Inquiry, Motorcycle, MotorcycleModel
from app.security import settings as security_settings
from app.utils import cache
from app.utils import db as db_module

SIMILAR = "/api/ai/vehicles/similar"
HEALTH = "/api/ai/inventory/health"
NOW = datetime.now(timezone.utc).replace(tzinfo=None)


@pytest.fixture
def db():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    db_module.Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    session.add(CarModel(id=1, make="Hyundai", model="Creta", body_type="SUV",
                         fuel_type="PETROL", transmission_type="MANUAL"))
    session.commit()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setattr(cache, "redis_client", fakeredis.FakeRedis())
    app.dependency_overrides[db_module.get_db] = lambda: db
    yield TestClient(app, headers={"X-API-Key": security_settings.api_key}, raise_server_exceptions=False)
    app.dependency_overrides.clear()


def add_cars(db, count, first_id=1, days=10, **fields):
    values = dict(car_model_id=1, year=2021, mileage_km=30_000, engine_cc=1500, status="AVAILABLE",
                  selling_price=1_000_000, purchase_price=800_000,
                  purchase_date=(NOW - timedelta(days=days)).date(), created_at=NOW)
    values.update(fields)
    for i in range(first_id, first_id + count):
        db.add(Car(id=i, **values))
    db.commit()


def similar(client, path="", **params):
    return client.get(SIMILAR + path, params={"vehicleId": 1, "type": "car", **params})


def health(client, vehicle_id, type="car"):
    return client.get(f"{HEALTH}/{vehicle_id}", params={"type": type})


@pytest.fixture
def count_queries(db):
    statements = []
    event.listen(db.get_bind(), "before_cursor_execute", lambda *a: statements.append(a[2]))

    def run(action):
        db.commit()
        db.expunge_all()
        statements.clear()
        action()
        return len(statements)

    return run


# ── Service, security and errors ──────────────────────────────────────────────

@pytest.mark.parametrize("database, redis, code, status", [
    (True, True, 200, "healthy"), (False, True, 503, "degraded"), (True, False, 503, "degraded"),
])
def test_health_check(client, monkeypatch, database, redis, code, status):
    monkeypatch.setattr("app.main.check_db_connection", lambda: database)
    monkeypatch.setattr(cache.CacheService, "check_connection", lambda: redis)
    response = client.get("/health", headers={"X-API-Key": ""})
    body = response.json()
    assert (response.status_code, body["status"]) == (code, status)
    assert body["checks"]["database"] == {"status": "up" if database else "down"}
    assert body["checks"]["redis"] == {"status": "up" if redis else "down"}


@pytest.mark.parametrize("method, path", [
    ("GET", SIMILAR), ("GET", SIMILAR + "/content"), ("GET", SIMILAR + "/collaborative"),
    ("POST", "/api/ai/leads/score"), ("POST", "/api/ai/leads/score/batch"),
    ("GET", HEALTH), ("GET", HEALTH + "/1"),
    ("DELETE", "/api/ai/cache/vehicles/1"), ("DELETE", "/api/ai/cache/inquiries/1"),
])
def test_api_key_is_required(client, method, path):
    for key, code in ((b"", 401), (b"wrong", 403), ("é".encode("latin-1"), 403), ("é".encode(), 403)):
        assert client.request(method, path, headers={b"X-API-Key": key}).status_code == code


def test_non_ascii_api_key_is_accepted_when_configured(client, monkeypatch):
    monkeypatch.setattr(security_settings, "api_key", "schlüssel")
    response = client.get(HEALTH, params={"type": "car"}, headers={b"X-API-Key": "schlüssel".encode()})
    assert response.status_code == 200


@pytest.mark.parametrize("env, detail", [("production", "An error occurred"), ("development", "secret-host")])
@pytest.mark.parametrize("path", ["", "/content", "/collaborative"])
def test_errors_hide_details_outside_development(client, monkeypatch, path, env, detail):
    def fail(*args, **kwargs):
        raise RuntimeError("secret-host")
    monkeypatch.setattr("app.api.v1.similarity._respond", fail)
    monkeypatch.setattr("app.main.settings.env", env)
    response = similar(client, path)
    assert response.status_code == 500
    assert response.json() == {"error": "Internal server error", "detail": detail}


# ── Concurrency ───────────────────────────────────────────────────────────────

def test_handlers_with_blocking_calls_run_in_the_thread_pool():
    from app.api.v1 import cache as cache_api
    from app.api.v1 import inventory_health, lead_scoring, similarity
    from app.main import health_check
    handlers = [r.endpoint for m in (similarity, lead_scoring, inventory_health, cache_api) for r in m.router.routes]
    assert len(handlers) == 9
    assert not [h.__name__ for h in handlers + [health_check] if inspect.iscoroutinefunction(h)]


@pytest.mark.parametrize("method, path, options", [
    ("GET", SIMILAR, {"params": {"vehicleId": 1, "type": "car"}}),
    ("GET", SIMILAR + "/collaborative", {"params": {"vehicleId": 1, "type": "car"}}),
    ("POST", "/api/ai/leads/score", {"json": {"inquiryId": 1}}),
    ("POST", "/api/ai/leads/score/batch", {"json": {"inquiryIds": [1]}}),
    ("GET", HEALTH, {"params": {"type": "car"}}),
    ("GET", HEALTH + "/1", {"params": {"type": "car"}}),
])
def test_many_parallel_requests_do_not_exhaust_the_connection_pool(
    client, tmp_path, method, path, options
):
    """Finished requests must return their connection while others wait for one."""
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", poolclass=QueuePool, pool_size=2,
                           max_overflow=0, pool_timeout=3, connect_args={"check_same_thread": False})
    db_module.Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    with factory() as session:
        session.add(CarModel(id=1, make="Hyundai", model="Creta"))
        session.add(Client(id=1))
        add_cars(session, 2)
        session.add(Inquiry(id=1, client_id=1, car_id=1, vehicle_type="CAR", status="OPEN", created_at=NOW))
        session.commit()

    def get_db():
        session = factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[db_module.get_db] = get_db

    async def send_all():
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test",
                                     headers={"X-API-Key": security_settings.api_key}) as http:
            return await asyncio.gather(*(http.request(method, path, **options) for _ in range(120)))

    responses = asyncio.run(send_all())
    engine.dispose()
    assert {r.status_code for r in responses} == {200}


# ── Similarity ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("path", ["", "/content"])
def test_missing_body_and_fuel_type_do_not_fail(client, db, path):
    db.add(CarModel(id=2, make="Tata", model="Unknown", body_type=None, fuel_type=None))
    add_cars(db, 2, car_model_id=2)
    response = similar(client, path)
    assert response.status_code == 200
    assert response.json()["suggestions"][0]["reason"] == "same brand, similar price, same model year"


@pytest.mark.parametrize("path", ["", "/content"])
def test_identical_vehicles_never_score_above_one(client, db, path):
    add_cars(db, 2, year=2005, mileage_km=55_000)
    for year in range(2005, 2013):
        db.query(Car).update({"year": year})
        db.commit()
        cache.redis_client.flushall()
        response = similar(client, path)
        assert response.status_code == 200, year
        assert response.json()["suggestions"][0]["score"] == 1.0


@pytest.mark.parametrize("path", ["", "/content"])
def test_second_request_is_cached(client, db, path):
    add_cars(db, 3)
    first, second = similar(client, path).json(), similar(client, path).json()
    assert (first["cached"], second["cached"]) == (False, True)
    assert first["suggestions"] == second["suggestions"]


def test_hybrid_and_content_do_not_share_a_cache_entry(client, db):
    add_cars(db, 3)
    similar(client)
    assert similar(client, "/content").json()["cached"] is False
    assert similar(client).json()["cached"] is True


def add_shared_interest(db):
    """10 clients who each inquired about cars 1-6"""
    for n in range(60):
        db.add(Inquiry(id=n + 1, client_id=n // 6 + 1, car_id=n % 6 + 1, vehicle_type="CAR",
                       status="OPEN", created_at=NOW))
    db.commit()


@pytest.mark.parametrize("path", ["", "/content", "/collaborative"])
def test_cached_result_honours_each_limit(client, db, path):
    add_cars(db, 6)
    add_shared_interest(db)
    sizes = [len(similar(client, path, limit=n).json()["suggestions"]) for n in (1, 5, 2)]
    assert sizes == [1, 5, 2]


@pytest.mark.parametrize("status", ["SOLD", "RESERVED"])
@pytest.mark.parametrize("path", ["", "/content", "/collaborative"])
def test_unavailable_vehicle_leaves_cached_results(client, db, path, status):
    add_cars(db, 6)
    add_shared_interest(db)
    similar(client, path)
    db.query(Car).filter(Car.id == 2).update({"status": status})
    db.commit()
    body = similar(client, path).json()
    assert body["cached"] is True
    assert 2 not in [s["vehicleId"] for s in body["suggestions"]]
    assert len(body["suggestions"]) == 4


def test_closest_match_ranks_first(client, db):
    db.add(CarModel(id=2, make="Tata", model="Harrier", body_type="SUV",
                    fuel_type="DIESEL", transmission_type="AUTOMATIC"))
    add_cars(db, 1)
    add_cars(db, 1, first_id=2, car_model_id=2)
    add_cars(db, 1, first_id=3, year=2008)
    add_cars(db, 1, first_id=4, selling_price=1_010_000)
    body = similar(client, "/content").json()
    assert [s["vehicleId"] for s in body["suggestions"]] == [4, 3, 2]


def test_candidates_closest_in_price_are_compared(client, db, monkeypatch):
    monkeypatch.setattr("app.services.content_similarity._MAX_CANDIDATES", 2)
    add_cars(db, 1)
    for i, price in ((2, 1_140_000), (3, 990_000), (4, 860_000), (5, 1_020_000)):
        add_cars(db, 1, first_id=i, selling_price=price)
    body = similar(client, "/content").json()
    assert [s["vehicleId"] for s in body["suggestions"]] == [3, 5]


def test_source_without_price_and_motorcycles(client, db):
    db.add(MotorcycleModel(id=1, make="Honda", model="Activa", vehicle_type="SCOOTER"))
    for i in (1, 2):
        db.add(Motorcycle(id=i, motorcycle_model_id=1, manufacture_year=2022, status="AVAILABLE"))
    db.commit()
    body = similar(client, "/content", type="motorcycle").json()
    assert [(s["vehicleId"], s["score"]) for s in body["suggestions"]] == [(2, 1.0)]


@pytest.mark.parametrize("path", ["/content", "/collaborative", ""])
def test_similarity_uses_a_fixed_number_of_queries(client, db, count_queries, path):
    for i in range(2, 32):
        db.add(CarModel(id=i, make="Tata", model=f"Model {i}", body_type="SUV"))
        add_cars(db, 1, first_id=i, car_model_id=i)
    add_cars(db, 1)
    add_shared_interest(db)
    assert count_queries(lambda: similar(client, path, limit=50)) <= 9


@pytest.mark.parametrize("path", ["", "/content", "/collaborative"])
def test_unknown_source_vehicle_is_404(client, db, path):
    add_cars(db, 6)
    add_shared_interest(db)
    assert similar(client, path, vehicleId=99).status_code == 404
    assert similar(client, path, vehicleId=1, type="motorcycle").status_code == 404
    similar(client, path)
    db.query(Car).filter(Car.id == 1).delete()
    db.commit()
    assert similar(client, path).status_code == 404  # also when a cached result exists


@pytest.mark.parametrize("path", ["", "/content", "/collaborative"])
@pytest.mark.parametrize("status", ["SOLD", "RESERVED", "MAINTENANCE"])
def test_only_available_vehicles_are_suggested(client, db, path, status):
    add_cars(db, 3)
    add_cars(db, 3, first_id=4, status=status)
    add_shared_interest(db)
    ids = {s["vehicleId"] for s in similar(client, path, limit=50).json()["suggestions"]}
    assert ids == {2, 3}


def test_collaborative_limit_is_filled_despite_unavailable_vehicles(client, db, monkeypatch):
    monkeypatch.setattr("app.api.v1.similarity.MAX_LIMIT", 2)
    add_cars(db, 1)
    add_cars(db, 5, first_id=2, status="SOLD")
    add_cars(db, 2, first_id=7)
    add_shared_interest(db)
    db.add_all(Inquiry(id=100 + i, client_id=1, car_id=i, vehicle_type="CAR", created_at=NOW) for i in (7, 8))
    db.commit()
    body = similar(client, "/collaborative").json()
    assert (body["method"], [s["vehicleId"] for s in body["suggestions"]]) == ("collaborative", [7, 8])


@pytest.mark.parametrize("path", ["", "/content", "/collaborative"])
def test_cached_results_show_the_current_price(client, db, path):
    add_cars(db, 6)
    add_shared_interest(db)
    similar(client, path)
    db.query(Car).filter(Car.id == 2).update({"selling_price": 950_000})
    db.commit()
    body = similar(client, path).json()
    prices = {s["vehicleId"]: s["details"]["price"] for s in body["suggestions"]}
    assert body["cached"] is True
    assert (prices[2], prices[3]) == (950_000, 1_000_000)


def test_price_is_no_reason_when_it_is_unknown(client, db):
    add_cars(db, 1, selling_price=None)
    add_cars(db, 1, first_id=2)
    assert "price" not in similar(client, "/content").json()["suggestions"][0]["reason"]


def test_collaborative_score_and_reason(client, db):
    """10 clients asked about both cars; car 2 has 5 more inquiries: 10 / (10 + 15 - 10)"""
    add_cars(db, 6)
    add_shared_interest(db)
    db.add_all(Inquiry(id=100 + i, client_id=50 + i, car_id=2, vehicle_type="CAR", created_at=NOW)
               for i in range(5))
    db.commit()
    body = similar(client, "/collaborative", limit=50).json()
    scores = {s["vehicleId"]: s["score"] for s in body["suggestions"]}
    assert body["method"] == "collaborative"
    assert (scores[2], scores[3]) == (0.6667, 1.0)
    assert body["suggestions"][0]["reason"] == "10 co-inquiries by similar clients"


def test_collaborative_falls_back_to_content_without_enough_data(client, db):
    add_cars(db, 2)
    assert similar(client, "/collaborative").json()["method"] == "content"


def test_hybrid_merges_both_engines(client, db):
    add_cars(db, 6)
    add_cars(db, 1, first_id=7)                            # content only
    db.query(Car).filter(Car.id == 6).update({"selling_price": 3_000_000})  # collaborative only
    add_shared_interest(db)
    body = similar(client).json()
    items = {s["vehicleId"]: s for s in body["suggestions"]}
    assert body["method"] == "hybrid"
    assert (items[2]["score"], items[6]["score"], items[7]["score"]) == (1.0, 0.4, 0.6)
    assert items[2]["reason"].endswith("petrol fuel + 10 co-inquiries by similar clients")


# ── Cache invalidation ────────────────────────────────────────────────────────

def test_invalidate_vehicle_removes_only_its_entries(client, db):
    add_cars(db, 6)
    add_shared_interest(db)
    for path in ("", "/content", "/collaborative"):
        similar(client, path)
    similar(client, vehicleId=2)
    assert client.delete("/api/ai/cache/vehicles/1", params={"type": "car"}).status_code == 204
    assert not [p for p in ("", "/content", "/collaborative") if similar(client, p).json()["cached"]]
    assert similar(client, vehicleId=2).json()["cached"] is True


def test_invalidate_inquiry(client, db):
    db.add(Client(id=1))
    db.add(Inquiry(id=1, client_id=1, status="OPEN", created_at=NOW))
    db.commit()
    score(client)
    assert score(client).json()["cached"] is True
    assert client.delete("/api/ai/cache/inquiries/1").status_code == 204
    assert score(client).json()["cached"] is False


def test_invalidation_reports_an_unavailable_cache(client, monkeypatch):
    monkeypatch.setattr(cache, "redis_client", None)
    assert client.delete("/api/ai/cache/inquiries/1").status_code == 503
    assert client.delete("/api/ai/cache/vehicles/1", params={"type": "car"}).status_code == 503


def test_empty_result_is_not_cached(client, db):
    add_cars(db, 1)
    assert similar(client).json()["suggestions"] == []
    add_cars(db, 1, first_id=2)
    assert len(similar(client).json()["suggestions"]) == 1


# ── Lead scoring ──────────────────────────────────────────────────────────────

def test_lead_score_uses_backend_values(client, db):
    db.add(Client(id=1, total_purchases=0))
    db.add(Reservation(id=1, client_id=1, status="FULFILLED"))
    db.add(Inquiry(id=1, client_id=1, inquiry_type="TEST_DRIVE_REQUEST", status="OPEN", created_at=NOW))
    db.commit()
    breakdown = client.post("/api/ai/leads/score", json={"inquiryId": 1}).json()["breakdown"]
    assert breakdown["inquiry_type"] == 20
    assert breakdown["reservation_status"] == 15


def score(client, inquiry_id=1):
    return client.post("/api/ai/leads/score", json={"inquiryId": inquiry_id})


def test_lead_score_highest_possible(client, db):
    add_cars(db, 1, selling_price=2_000_000)
    db.add(Client(id=1, total_purchases=3))
    db.add(Reservation(id=1, client_id=1, status="CANCELLED"))
    db.add(Reservation(id=2, client_id=1, status="CONFIRMED"))
    for i in range(1, 6):
        db.add(Inquiry(id=i, client_id=1, car_id=1, vehicle_type="CAR", inquiry_type="TEST_DRIVE",
                       status="RESPONDED", created_at=NOW, response_date=NOW + timedelta(hours=1)))
    db.commit()
    body = score(client).json()
    assert (body["score"], body["priority"]) == (100, "Hot")


def test_lead_score_unknown_inquiry_or_client(client, db):
    db.add(Inquiry(id=1, client_id=77, status="OPEN", created_at=NOW))
    db.commit()
    assert score(client, 1).status_code == 404
    assert score(client, 2).status_code == 404


def test_lead_batch_equals_single_scores(client, db, count_queries):
    add_cars(db, 3, selling_price=900_000)
    db.add(MotorcycleModel(id=1, make="Honda", model="Activa"))
    db.add(Motorcycle(id=1, motorcycle_model_id=1, manufacture_year=2022, selling_price=450_000))
    for c in range(1, 11):
        db.add(Client(id=c, total_purchases=c % 4))
        db.add(Reservation(id=c, client_id=c, status=["PENDING", "EXPIRED", "CONFIRMED"][c % 3]))
        for k in range(c % 6 + 1):
            old = timedelta(days=100 if k == 1 else k)
            on_car = k % 2 == 0
            db.add(Inquiry(id=c * 10 + k, client_id=c, vehicle_type="CAR" if on_car else "MOTORCYCLE",
                           car_id=c % 3 + 1 if on_car else None, motorcycle_id=None if on_car else 1,
                           inquiry_type="FINANCING", status="OPEN", created_at=NOW - old))
    db.commit()
    ids = [row[0] for row in db.query(Inquiry.id)]
    fields = ("inquiryId", "clientId", "score", "priority", "breakdown")
    single = {i: [score(client, i).json()[f] for f in fields] for i in ids}
    assert len({v[2] for v in single.values()}) > 5
    cache.redis_client.flushall()

    batch = {}
    queries = count_queries(lambda: batch.update(
        client.post("/api/ai/leads/score/batch", json={"inquiryIds": ids + [999]}).json()))
    assert {r["inquiryId"]: [r[f] for f in fields] for r in batch["results"]} == single
    assert batch["failedIds"] == [999]
    assert queries == 6


def test_lead_batch_is_sorted_and_without_duplicates(client, db):
    for i, purchases in ((1, 0), (2, 3), (3, 1), (4, 1)):
        db.add(Client(id=i, total_purchases=purchases))
        db.add(Inquiry(id=i, client_id=i, status="OPEN", created_at=NOW))
    db.commit()
    score(client, 4)  # one cached result must not change the order
    for _ in range(2):
        body = client.post("/api/ai/leads/score/batch",
                           json={"inquiryIds": [4, 1, 2, 4, 3, 77, 77]}).json()
        assert [r["inquiryId"] for r in body["results"]] == [2, 3, 4, 1]
        assert (body["totalScored"], body["failedIds"]) == (4, [77])


# ── Inventory health ──────────────────────────────────────────────────────────

def test_health_requires_api_key(client):
    assert client.get(HEALTH, params={"type": "car"}, headers={"X-API-Key": "wrong"}).status_code == 403


def test_health_unknown_and_out_of_stock(client, db):
    add_cars(db, 1, status="SOLD")
    assert health(client, 1).status_code == 409
    assert health(client, 99).status_code == 404


def test_health_new_vehicle_is_healthy(client, db):
    add_cars(db, 1, days=3)
    body = health(client, 1).json()
    assert (body["healthLabel"], body["urgency"]) == ("HEALTHY", "LOW")
    assert body["breakdown"] == {"age": 50, "demand": 15, "price": 10}
    assert body["marketPrice"] is None and body["marketPositionDelta"] is None


def test_health_old_overpriced_vehicle_is_stale(client, db):
    add_cars(db, 1, days=120, selling_price=1_250_000)
    add_cars(db, 3, first_id=2, status="SOLD")
    for i in (2, 3, 4):
        db.add(Sale(id=i, car_id=i, sale_price=1_000_000, sale_date=NOW - timedelta(days=20)))
    db.commit()
    body = health(client, 1).json()
    assert (body["healthLabel"], body["healthScore"], body["urgency"]) == ("STALE", 0, "HIGH")
    assert (body["marketBasis"], body["marketPrice"], body["marketPositionDelta"]) == ("SALES", 1_000_000, 25.0)
    assert body["suggestedAction"] == "Consider a price reduction of about 20% to match similar vehicles"


def test_health_warns_when_market_is_below_cost(client, db):
    add_cars(db, 1, days=120, selling_price=1_250_000, purchase_price=1_100_000)
    add_cars(db, 3, first_id=2)
    body = health(client, 1).json()
    assert body["marketBasis"] == "LISTINGS"
    assert body["suggestedAction"].endswith("this is below the purchase price")


def test_health_ignores_old_sales_and_other_model_years(client, db):
    add_cars(db, 1)
    add_cars(db, 3, first_id=2, status="SOLD")
    add_cars(db, 3, first_id=5, year=2015)
    for i in (2, 3, 4):
        db.add(Sale(id=i, car_id=i, sale_price=1_000_000, sale_date=NOW - timedelta(days=400)))
    db.commit()
    assert health(client, 1).json()["marketBasis"] is None


def test_health_demand_improves_the_label(client, db):
    add_cars(db, 1, days=120)
    assert health(client, 1).json()["healthLabel"] == "STALE"
    for i in range(3):
        db.add(Inquiry(id=i + 1, client_id=i + 1, car_id=1, vehicle_type="CAR", created_at=NOW))
    db.add(Inquiry(id=9, client_id=9, car_id=1, vehicle_type="CAR", created_at=NOW - timedelta(days=45)))
    db.commit()
    body = health(client, 1).json()
    assert (body["healthLabel"], body["recentInquiries"]) == ("AT_RISK", 3)


def test_health_special_statuses(client, db):
    add_cars(db, 1, days=120, status="RESERVED")
    add_cars(db, 1, first_id=2, days=120, status="MAINTENANCE")
    add_cars(db, 1, first_id=3, selling_price=None)
    reserved = health(client, 1).json()
    assert reserved["urgency"] == "LOW" and reserved["suggestedAction"].startswith("Reserved")
    assert "maintenance" in health(client, 2).json()["suggestedAction"]
    assert health(client, 3).json()["suggestedAction"] == "Set a selling price"


def test_health_motorcycle_without_purchase_date_uses_created_at(client, db):
    db.add(MotorcycleModel(id=1, make="Honda", model="Activa", vehicle_type="SCOOTER"))
    db.add(Motorcycle(id=1, motorcycle_model_id=1, manufacture_year=2022, status="AVAILABLE",
                      selling_price=70_000, created_at=NOW - timedelta(days=75)))
    db.commit()
    assert health(client, 1, "motorcycle").json()["daysInInventory"] == 75


def test_health_list_is_worst_first_with_totals_and_paging(client, db):
    add_cars(db, 2, days=5)
    add_cars(db, 1, first_id=3, days=200)
    add_cars(db, 1, first_id=4, days=70)
    add_cars(db, 1, first_id=5, days=300, status="SOLD")
    body = client.get(HEALTH, params={"type": "car"}).json()
    assert [v["vehicleId"] for v in body["vehicles"]] == [3, 4, 1, 2]
    assert body["summary"] == {"total": 4, "healthy": 2, "atRisk": 1, "stale": 1}

    body = client.get(HEALTH, params={"type": "car", "label": "HEALTHY", "limit": 1, "offset": 1}).json()
    assert [v["vehicleId"] for v in body["vehicles"]] == [2]
    assert (body["totalMatching"], body["summary"]["total"]) == (2, 4)


def test_health_list_uses_a_fixed_number_of_queries(client, db, count_queries):
    add_cars(db, 50)
    assert count_queries(lambda: client.get(HEALTH, params={"type": "car"})) == 4
