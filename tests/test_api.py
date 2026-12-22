"""API tests: the real app on in-memory SQLite and fakeredis"""
from datetime import datetime, timedelta, timezone

import fakeredis
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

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
    # The app registers a MySQL-only statement for every engine
    event.remove(Engine, "connect", db_module.set_mysql_pragma)
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    db_module.Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    session.add(CarModel(id=1, make="Hyundai", model="Creta", body_type="SUV",
                         fuel_type="PETROL", transmission_type="MANUAL"))
    session.commit()
    yield session
    session.close()
    engine.dispose()
    event.listen(Engine, "connect", db_module.set_mysql_pragma)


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


@pytest.mark.parametrize("path", ["", "/content", "/collaborative"])
def test_sold_vehicle_leaves_cached_results(client, db, path):
    add_cars(db, 6)
    add_shared_interest(db)
    similar(client, path)
    db.query(Car).filter(Car.id == 2).update({"status": "SOLD"})
    db.commit()
    body = similar(client, path).json()
    assert body["cached"] is True
    assert 2 not in [s["vehicleId"] for s in body["suggestions"]]
    assert len(body["suggestions"]) == 4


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


def test_health_list_uses_a_fixed_number_of_queries(client, db):
    statements = []
    event.listen(db.get_bind(), "before_cursor_execute", lambda *a: statements.append(a[2]))
    add_cars(db, 50)
    statements.clear()
    db.expire_all()
    client.get(HEALTH, params={"type": "car"})
    assert len(statements) == 4
