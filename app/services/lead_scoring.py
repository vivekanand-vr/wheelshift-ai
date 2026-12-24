"""Lead scoring service — ranks inquiries by conversion likelihood"""
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Set, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.lead_models import Client, Reservation
from app.models.vehicle_models import Car, Inquiry, Motorcycle

logger = logging.getLogger(__name__)
settings = get_settings()

def _scaled(points: int, default_max: int, weight: int) -> int:
    """Scale points defined for the default weight of a signal to its configured weight."""
    return round(points * weight / default_max)


# ── Lookup tables ────────────────────────────────────────────────────────────

# inquiry_type is free text in the backend, so every spelling in use is listed here.
_INQUIRY_TYPE_POINTS: Dict[str, int] = {
    "TEST_DRIVE": 20,
    "TEST_DRIVE_REQUEST": 20,
    "PURCHASE_INQUIRY": 18,
    "PURCHASE": 18,
    "PRICE_NEGOTIATION": 18,
    "FINANCING": 15,
    "FINANCING_INQUIRY": 15,
    "VISIT": 12,
    "GENERAL_INFO": 5,
    "GENERAL": 5,
    "VEHICLE_INFO": 5,
}

_RESERVATION_STATUS_POINTS: Dict[str, int] = {
    "FULFILLED": 15,  # became a sale
    "CONFIRMED": 15,
    "PENDING": 10,
    "EXPIRED": 6,
    "CANCELLED": 6,
}


# ── Result data classes ──────────────────────────────────────────────────────

@dataclass
class SignalBreakdown:
    purchasing_history: int
    inquiry_type: int
    reservation_status: int
    inquiry_frequency: int
    response_engagement: int
    vehicle_price_band: int


@dataclass
class LeadScoreResult:
    inquiry_id: int
    client_id: int
    score: int
    priority: str
    breakdown: SignalBreakdown
    scored_at: datetime


# ── Service ──────────────────────────────────────────────────────────────────

class LeadScoringService:
    """
    Scores inquiries on a 0–100 scale using a weighted sum of six signals.

    Thresholds (configurable via settings):
        Hot  ≥ ls_hot_threshold  (default 70)
        Warm ≥ ls_warm_threshold (default 40)
        Cold < ls_warm_threshold
    """

    def __init__(self, db: Session):
        self.db = db

    # ── Public API ────────────────────────────────────────────────────────────

    def score_inquiry(self, inquiry_id: int) -> Optional[LeadScoreResult]:
        """
        Score a single inquiry.

        Returns:
            LeadScoreResult, or None if the inquiry or its client is not found.
        """
        results, _ = self.score_batch([inquiry_id])
        if not results:
            logger.warning(f"Inquiry {inquiry_id} not found")
            return None
        return results[0]

    def score_batch(
        self, inquiry_ids: List[int]
    ) -> Tuple[List[LeadScoreResult], List[int]]:
        """
        Score a list of inquiries. The number of queries does not depend on the list size.

        Returns:
            (results, failed_ids)
            failed_ids — inquiry IDs that could not be scored (not found).
        """
        if not inquiry_ids:
            return [], []

        # Bulk load inquiries
        inquiries = (
            self.db.query(Inquiry)
            .filter(Inquiry.id.in_(inquiry_ids))
            .all()
        )
        inquiry_map: Dict[int, Inquiry] = {i.id: i for i in inquiries}
        failed_ids = [iid for iid in inquiry_ids if iid not in inquiry_map]

        if not inquiry_map:
            return [], failed_ids

        # Bulk load clients for found inquiries
        unique_client_ids = list({i.client_id for i in inquiry_map.values() if i.client_id})
        clients = (
            self.db.query(Client)
            .filter(Client.id.in_(unique_client_ids))
            .all()
        )
        client_map: Dict[int, Client] = {c.id: c for c in clients}

        reservations = self._load_reservation_statuses(unique_client_ids)
        inquiry_counts = self._load_inquiry_counts(unique_client_ids)
        car_prices = self._load_prices(Car, {i.car_id for i in inquiry_map.values()})
        motorcycle_prices = self._load_prices(
            Motorcycle, {i.motorcycle_id for i in inquiry_map.values()}
        )

        results: List[LeadScoreResult] = []
        for iid, inquiry in inquiry_map.items():
            client = client_map.get(inquiry.client_id)
            if client is None:
                logger.warning(f"Client {inquiry.client_id} missing for inquiry {iid}")
                failed_ids.append(iid)
                continue

            vehicle_type = (inquiry.vehicle_type or "").upper()
            price = None
            if vehicle_type == "CAR":
                price = car_prices.get(inquiry.car_id)
            elif vehicle_type == "MOTORCYCLE":
                price = motorcycle_prices.get(inquiry.motorcycle_id)

            results.append(self._compute(
                inquiry,
                client,
                reservations.get(client.id, []),
                inquiry_counts.get(client.id, 0),
                price,
            ))

        return results, failed_ids

    # ── Bulk loading ──────────────────────────────────────────────────────────

    def _load_reservation_statuses(self, client_ids: List[int]) -> Dict[int, List[str]]:
        """Statuses of all reservations each client has ever had."""
        rows = (
            self.db.query(Reservation.client_id, Reservation.status)
            .filter(Reservation.client_id.in_(client_ids))
            .distinct()
            .all()
        )
        statuses: Dict[int, List[str]] = {}
        for client_id, status in rows:
            statuses.setdefault(client_id, []).append(status)
        return statuses

    def _load_inquiry_counts(self, client_ids: List[int]) -> Dict[int, int]:
        """Number of inquiries per client in the trailing window."""
        window_start = datetime.now(tz=timezone.utc) - timedelta(
            days=settings.ls_frequency_window_days
        )
        rows = (
            self.db.query(Inquiry.client_id, func.count(Inquiry.id))
            .filter(
                Inquiry.client_id.in_(client_ids),
                Inquiry.created_at >= window_start,
            )
            .group_by(Inquiry.client_id)
            .all()
        )
        return {row[0]: row[1] for row in rows}

    def _load_prices(self, entity, vehicle_ids: Set[Optional[int]]) -> Dict[int, float]:
        """Selling price per vehicle; vehicles without a price are left out."""
        ids = [vid for vid in vehicle_ids if vid is not None]
        if not ids:
            return {}
        rows = self.db.query(entity.id, entity.selling_price).filter(entity.id.in_(ids)).all()
        return {row[0]: float(row[1]) for row in rows if row[1] is not None}

    # ── Core computation ──────────────────────────────────────────────────────

    def _compute(
        self,
        inquiry: Inquiry,
        client: Client,
        reservation_statuses: List[str],
        inquiry_count: int,
        vehicle_price: Optional[float],
    ) -> LeadScoreResult:
        breakdown = SignalBreakdown(
            purchasing_history=self._signal_purchase_history(client),
            inquiry_type=self._signal_inquiry_type(inquiry),
            reservation_status=self._signal_reservation(reservation_statuses),
            inquiry_frequency=self._signal_inquiry_frequency(inquiry_count),
            response_engagement=self._signal_response_engagement(inquiry),
            vehicle_price_band=self._signal_price_band(vehicle_price),
        )

        raw_total = (
            breakdown.purchasing_history
            + breakdown.inquiry_type
            + breakdown.reservation_status
            + breakdown.inquiry_frequency
            + breakdown.response_engagement
            + breakdown.vehicle_price_band
        )
        score = min(max(raw_total, 0), 100)

        return LeadScoreResult(
            inquiry_id=inquiry.id,
            client_id=inquiry.client_id,
            score=score,
            priority=self._label(score),
            breakdown=breakdown,
            scored_at=datetime.now(tz=timezone.utc),
        )

    # ── Signal calculators ────────────────────────────────────────────────────

    def _signal_purchase_history(self, client: Client) -> int:
        """
        Signal 1 — Prior purchase history (max 30 pts).
        Uses client.total_purchases maintained by the backend on each sale.
        """
        count = client.total_purchases or 0
        points = 30 if count >= 3 else 22 if count == 2 else 15 if count == 1 else 0
        return _scaled(points, 30, settings.ls_weight_purchase_history)

    def _signal_inquiry_type(self, inquiry: Inquiry) -> int:
        """
        Signal 2 — Inquiry type intent (max 20 pts).
        Maps inquiry_type to a fixed point value, ignoring case and separators
        ("Test Drive" and "test-drive" both match TEST_DRIVE).
        """
        key = re.sub(r"[^A-Z0-9]+", "_", (inquiry.inquiry_type or "").upper()).strip("_")
        if key and key not in _INQUIRY_TYPE_POINTS:
            logger.info(f"Unknown inquiry type {key!r} for inquiry {inquiry.id}")
        return _scaled(_INQUIRY_TYPE_POINTS.get(key, 3), 20, settings.ls_weight_inquiry_type)

    def _signal_reservation(self, statuses: List[str]) -> int:
        """
        Signal 3 — Reservation status (max 15 pts).
        Takes the highest points from all reservations the client has ever had.
        """
        best = max(
            (_RESERVATION_STATUS_POINTS.get((status or "").upper(), 0) for status in statuses),
            default=0,
        )
        return _scaled(best, 15, settings.ls_weight_reservation)

    def _signal_inquiry_frequency(self, count: int) -> int:
        """
        Signal 4 — Recent inquiry frequency (max 15 pts).
        Counts all inquiries the client made in the trailing window.
        """
        # At least 3: the current inquiry counts
        points = 15 if count >= 5 else 10 if count >= 3 else 6 if count == 2 else 3
        return _scaled(points, 15, settings.ls_weight_inquiry_frequency)

    def _signal_response_engagement(self, inquiry: Inquiry) -> int:
        """
        Signal 5 — Staff response engagement (max 10 pts).
        Combines inquiry status flag (+5) and first-response latency (+5 / +3 / 0).
        """
        pts = 0
        status = (inquiry.status or "").upper()
        if status in ("RESPONDED", "IN_PROGRESS"):
            pts += 5

        if inquiry.response_date and inquiry.created_at:
            response_dt = inquiry.response_date
            created_dt = inquiry.created_at
            # Normalise to naive for arithmetic (MySQL timestamps are naive)
            if getattr(response_dt, "tzinfo", None):
                response_dt = response_dt.replace(tzinfo=None)
            if getattr(created_dt, "tzinfo", None):
                created_dt = created_dt.replace(tzinfo=None)
            hours_elapsed = (response_dt - created_dt).total_seconds() / 3600
            if 0 <= hours_elapsed < 2:
                pts += 5
            elif 2 <= hours_elapsed < 24:
                pts += 3

        return _scaled(pts, 10, settings.ls_weight_response_engage)

    def _signal_price_band(self, selling_price: Optional[float]) -> int:
        """
        Signal 6 — Vehicle price band (max 10 pts).
        Premium vehicles attract deliberate, high-intent buyers.
        Prices are in INR.
        """
        if selling_price is None:
            points = 2
        elif selling_price > 1_500_000:
            points = 10
        elif selling_price >= 800_000:
            points = 7
        elif selling_price >= 400_000:
            points = 5
        else:
            points = 3
        return _scaled(points, 10, settings.ls_weight_price_band)

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _label(score: int) -> str:
        if score >= settings.ls_hot_threshold:
            return "Hot"
        if score >= settings.ls_warm_threshold:
            return "Warm"
        return "Cold"
