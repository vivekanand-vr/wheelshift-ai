"""Unit tests for the lead scoring service"""
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest

from app.services.lead_scoring import (
    LeadScoringService,
)


# ── Fixtures ─────────────────────────────────────────────────────────────────


def _make_client(purchase_count: int = 0):
    client = MagicMock()
    client.id = 1
    client.total_purchases = purchase_count  # matches actual DB column name
    return client


def _make_inquiry(
    inquiry_id: int = 10,
    client_id: int = 1,
    inquiry_type: str = "GENERAL_INFO",
    status: str = "OPEN",
    vehicle_type: str = "CAR",
    car_id: int = 5,
    motorcycle_id=None,
    created_at=None,
    response_date=None,
):
    inq = MagicMock()
    inq.id = inquiry_id
    inq.client_id = client_id
    inq.inquiry_type = inquiry_type
    inq.status = status
    inq.vehicle_type = vehicle_type
    inq.car_id = car_id
    inq.motorcycle_id = motorcycle_id
    inq.created_at = created_at or datetime(2026, 1, 1, 10, 0, 0)
    inq.response_date = response_date
    return inq


def _make_service(db=None):
    if db is None:
        db = MagicMock()
    return LeadScoringService(db)


# ── Signal 1: Purchase history ────────────────────────────────────────────────


def test_signal_purchase_history_zero():
    svc = _make_service()
    assert svc._signal_purchase_history(_make_client(0)) == 0


def test_signal_purchase_history_one():
    svc = _make_service()
    assert svc._signal_purchase_history(_make_client(1)) == 15


def test_signal_purchase_history_two():
    svc = _make_service()
    assert svc._signal_purchase_history(_make_client(2)) == 22


def test_signal_purchase_history_three_or_more():
    svc = _make_service()
    assert svc._signal_purchase_history(_make_client(3)) == 30
    assert svc._signal_purchase_history(_make_client(10)) == 30


def test_signal_purchase_history_none_treated_as_zero():
    client = _make_client(0)
    client.total_purchases = None
    svc = _make_service()
    assert svc._signal_purchase_history(client) == 0


# ── Signal 2: Inquiry type ────────────────────────────────────────────────────


def test_signal_inquiry_type_test_drive():
    svc = _make_service()
    assert svc._signal_inquiry_type(_make_inquiry(inquiry_type="TEST_DRIVE")) == 20


def test_signal_inquiry_type_purchase_inquiry():
    svc = _make_service()
    assert svc._signal_inquiry_type(_make_inquiry(inquiry_type="PURCHASE_INQUIRY")) == 18


def test_signal_inquiry_type_price_negotiation():
    svc = _make_service()
    assert svc._signal_inquiry_type(_make_inquiry(inquiry_type="PRICE_NEGOTIATION")) == 18


def test_signal_inquiry_type_financing():
    svc = _make_service()
    assert svc._signal_inquiry_type(_make_inquiry(inquiry_type="FINANCING")) == 15


def test_signal_inquiry_type_visit():
    svc = _make_service()
    assert svc._signal_inquiry_type(_make_inquiry(inquiry_type="VISIT")) == 12


def test_signal_inquiry_type_general_info():
    svc = _make_service()
    assert svc._signal_inquiry_type(_make_inquiry(inquiry_type="GENERAL_INFO")) == 5


def test_signal_inquiry_type_unknown_falls_back_to_minimum():
    svc = _make_service()
    assert svc._signal_inquiry_type(_make_inquiry(inquiry_type="SOMETHING_RANDOM")) == 3


def test_signal_inquiry_type_none_falls_back_to_minimum():
    svc = _make_service()
    assert svc._signal_inquiry_type(_make_inquiry(inquiry_type=None)) == 3


def test_signal_inquiry_type_case_insensitive():
    svc = _make_service()
    assert svc._signal_inquiry_type(_make_inquiry(inquiry_type="test_drive")) == 20


@pytest.mark.parametrize("inquiry_type, points", [
    ("TEST_DRIVE_REQUEST", 20),
    ("PURCHASE", 18),
    ("FINANCING_INQUIRY", 15),
    ("VEHICLE_INFO", 5),
    ("GENERAL", 5),
    ("Test Drive", 20),
    (" test-drive ", 20),
])
def test_signal_inquiry_type_backend_spellings(inquiry_type, points):
    svc = _make_service()
    assert svc._signal_inquiry_type(_make_inquiry(inquiry_type=inquiry_type)) == points


# ── Signal 3: Reservation status ─────────────────────────────────────────────


def test_signal_reservation_confirmed():
    svc = _make_service()
    assert svc._signal_reservation(["CONFIRMED"]) == 15


def test_signal_reservation_fulfilled():
    svc = _make_service()
    assert svc._signal_reservation(["FULFILLED"]) == 15


def test_signal_reservation_pending():
    svc = _make_service()
    assert svc._signal_reservation(["PENDING"]) == 10


def test_signal_reservation_expired():
    svc = _make_service()
    assert svc._signal_reservation(["EXPIRED"]) == 6


def test_signal_reservation_cancelled():
    svc = _make_service()
    assert svc._signal_reservation(["CANCELLED"]) == 6


def test_signal_reservation_no_history():
    svc = _make_service()
    assert svc._signal_reservation([]) == 0


def test_signal_reservation_picks_highest_status():
    """When a client has multiple reservations, the best score wins."""
    svc = _make_service()
    assert svc._signal_reservation(["EXPIRED", "CONFIRMED", "CANCELLED"]) == 15


# ── Signal 4: Inquiry frequency ───────────────────────────────────────────────


def test_signal_inquiry_frequency_five_or_more():
    svc = _make_service()
    assert svc._signal_inquiry_frequency(5) == 15


def test_signal_inquiry_frequency_six():
    svc = _make_service()
    assert svc._signal_inquiry_frequency(6) == 15


def test_signal_inquiry_frequency_four():
    svc = _make_service()
    assert svc._signal_inquiry_frequency(4) == 10


def test_signal_inquiry_frequency_three():
    svc = _make_service()
    assert svc._signal_inquiry_frequency(3) == 10


def test_signal_inquiry_frequency_two():
    svc = _make_service()
    assert svc._signal_inquiry_frequency(2) == 6


def test_signal_inquiry_frequency_one():
    svc = _make_service()
    assert svc._signal_inquiry_frequency(1) == 3


def test_signal_inquiry_frequency_zero_treated_as_one():
    svc = _make_service()
    assert svc._signal_inquiry_frequency(0) == 3


# ── Signal 5: Response engagement ────────────────────────────────────────────


def test_signal_response_engagement_responded_and_fast():
    now = datetime(2026, 1, 1, 10, 0, 0)
    inq = _make_inquiry(
        status="RESPONDED",
        created_at=now,
        response_date=now + timedelta(hours=1),
    )
    svc = _make_service()
    assert svc._signal_response_engagement(inq) == 10


def test_signal_response_engagement_responded_and_medium():
    now = datetime(2026, 1, 1, 10, 0, 0)
    inq = _make_inquiry(
        status="RESPONDED",
        created_at=now,
        response_date=now + timedelta(hours=12),
    )
    svc = _make_service()
    assert svc._signal_response_engagement(inq) == 8  # 5 (status) + 3 (2-24h)


def test_signal_response_engagement_responded_slow():
    now = datetime(2026, 1, 1, 10, 0, 0)
    inq = _make_inquiry(
        status="RESPONDED",
        created_at=now,
        response_date=now + timedelta(hours=30),
    )
    svc = _make_service()
    assert svc._signal_response_engagement(inq) == 5  # 5 (status) + 0 (>24h)


def test_signal_response_engagement_in_progress_no_response():
    inq = _make_inquiry(status="IN_PROGRESS", response_date=None)
    svc = _make_service()
    assert svc._signal_response_engagement(inq) == 5  # status only


def test_signal_response_engagement_open_no_response():
    inq = _make_inquiry(status="OPEN", response_date=None)
    svc = _make_service()
    assert svc._signal_response_engagement(inq) == 0


def test_signal_response_engagement_capped_at_ten():
    """Sanity: score never exceeds 10."""
    now = datetime(2026, 1, 1, 10, 0, 0)
    inq = _make_inquiry(
        status="RESPONDED",
        created_at=now,
        response_date=now + timedelta(minutes=30),
    )
    svc = _make_service()
    assert svc._signal_response_engagement(inq) <= 10


def test_signal_response_before_inquiry_is_ignored():
    now = datetime(2026, 1, 1, 10, 0, 0)
    inq = _make_inquiry(created_at=now, response_date=now - timedelta(days=5))
    assert _make_service()._signal_response_engagement(inq) == 0


# ── Weights ───────────────────────────────────────────────────────────────────


def test_weights_scale_every_tier(monkeypatch):
    for name, weight in (("purchase_history", 40), ("inquiry_type", 10), ("reservation", 20),
                         ("inquiry_frequency", 10), ("response_engage", 20), ("price_band", 0)):
        monkeypatch.setattr(f"app.services.lead_scoring.settings.ls_weight_{name}", weight)
    svc = _make_service()
    assert [svc._signal_purchase_history(_make_client(n)) for n in (0, 1, 2, 3)] == [0, 20, 29, 40]
    assert svc._signal_inquiry_type(_make_inquiry(inquiry_type="TEST_DRIVE")) == 10
    assert svc._signal_reservation(["CONFIRMED"]) == 20
    assert svc._signal_inquiry_frequency(5) == 10
    assert svc._signal_response_engagement(_make_inquiry(status="RESPONDED")) == 10
    assert svc._signal_price_band(2_000_000) == 0


# ── Signal 6: Vehicle price band ─────────────────────────────────────────────


def test_signal_price_band_premium():
    svc = _make_service()
    assert svc._signal_price_band(2_000_000) == 10


def test_signal_price_band_upper_mid():
    svc = _make_service()
    assert svc._signal_price_band(1_200_000) == 7


def test_signal_price_band_mid():
    svc = _make_service()
    assert svc._signal_price_band(600_000) == 5


def test_signal_price_band_budget():
    svc = _make_service()
    assert svc._signal_price_band(300_000) == 3


def test_signal_price_band_none():
    svc = _make_service()
    assert svc._signal_price_band(None) == 2


def test_signal_price_band_exact_boundary_800k():
    svc = _make_service()
    assert svc._signal_price_band(800_000) == 7


def test_signal_price_band_exact_boundary_400k():
    svc = _make_service()
    assert svc._signal_price_band(400_000) == 5


# ── Label computation ─────────────────────────────────────────────────────────


def test_label_hot():
    assert LeadScoringService._label(70) == "Hot"
    assert LeadScoringService._label(100) == "Hot"
    assert LeadScoringService._label(85) == "Hot"


def test_label_warm():
    assert LeadScoringService._label(40) == "Warm"
    assert LeadScoringService._label(69) == "Warm"


def test_label_cold():
    assert LeadScoringService._label(0) == "Cold"
    assert LeadScoringService._label(39) == "Cold"


def test_label_boundary_hot_warm():
    assert LeadScoringService._label(70) == "Hot"
    assert LeadScoringService._label(69) == "Warm"


def test_label_boundary_warm_cold():
    assert LeadScoringService._label(40) == "Warm"
    assert LeadScoringService._label(39) == "Cold"


# ── score_batch ───────────────────────────────────────────────────────────────


def test_score_batch_empty_returns_empty():
    svc = _make_service()
    results, failed = svc.score_batch([])
    assert results == []
    assert failed == []


def test_score_batch_missing_ids_tracked():
    db = MagicMock()
    # Return empty list from bulk inquiry query
    db.query.return_value.filter.return_value.all.return_value = []
    svc = _make_service(db)
    results, failed = svc.score_batch([101, 102])
    assert results == []
    assert set(failed) == {101, 102}
