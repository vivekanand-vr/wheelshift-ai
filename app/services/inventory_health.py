"""Inventory health service — finds vehicles that tie up capital too long"""
import logging
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from statistics import median
from typing import Dict, List, Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.models.lead_models import Sale
from app.models.vehicle_models import Car, Inquiry, Motorcycle

logger = logging.getLogger(__name__)
settings = get_settings()

# Vehicles with these statuses have left the inventory
OUT_OF_STOCK = ("SOLD", "EXPORTED")

HEALTHY, AT_RISK, STALE = "HEALTHY", "AT_RISK", "STALE"
_URGENCY = {HEALTHY: "LOW", AT_RISK: "MEDIUM", STALE: "HIGH"}

# Only sales and listings of the same model within this many model years are compared
_YEAR_RANGE = 2


@dataclass
class HealthBreakdown:
    age: int            # 0-50
    demand: int         # 0-30
    price: int          # 0-20


@dataclass
class HealthResult:
    vehicle_id: int
    vehicle_type: str
    make: str
    model: str
    year: int
    status: str
    health_label: str
    health_score: int
    breakdown: HealthBreakdown
    days_in_inventory: int
    recent_inquiries: int
    selling_price: Optional[float]
    market_price: Optional[float]
    market_basis: Optional[str]              # SALES / LISTINGS / None
    market_position_delta: Optional[float]   # % above (+) or below (-) the market price
    urgency: str
    suggested_action: str


class InventoryHealthService:
    """
    Scores unsold vehicles on a 0-100 scale; a higher score is healthier.

        age    (50)  days since purchase
        demand (30)  inquiries in the last ih_demand_window_days days
        price  (20)  selling price against the median of comparable vehicles

    All data is loaded with a fixed number of queries, however many vehicles are scored.
    """

    def __init__(self, db: Session):
        self.db = db
        self.now = datetime.now(timezone.utc).replace(tzinfo=None)  # MySQL datetimes are naive UTC

    # ── Public API ────────────────────────────────────────────────────────────

    def get_vehicle(self, vehicle_type: str, vehicle_id: int):
        """Return the vehicle row, or None if it does not exist."""
        return self._vehicle_query(vehicle_type).filter(
            self._entity(vehicle_type).id == vehicle_id
        ).first()

    def assess_one(self, vehicle_type: str, vehicle) -> HealthResult:
        return self._assess(vehicle_type, [vehicle])[0]

    def assess_inventory(self, vehicle_type: str) -> List[HealthResult]:
        """Assess every vehicle in stock, worst first."""
        entity = self._entity(vehicle_type)
        vehicles = self._vehicle_query(vehicle_type).filter(entity.status.notin_(OUT_OF_STOCK)).all()
        results = self._assess(vehicle_type, vehicles)
        results.sort(key=lambda r: (r.health_score, -r.days_in_inventory, r.vehicle_id))
        return results

    # ── Data loading ──────────────────────────────────────────────────────────

    @staticmethod
    def _entity(vehicle_type: str):
        return Car if vehicle_type == "car" else Motorcycle

    def _vehicle_query(self, vehicle_type: str):
        relation = Car.car_model if vehicle_type == "car" else Motorcycle.motorcycle_model
        return self.db.query(self._entity(vehicle_type)).options(joinedload(relation))

    @staticmethod
    def _model_and_year(vehicle_type: str, vehicle) -> Tuple[object, int, int]:
        if vehicle_type == "car":
            return vehicle.car_model, vehicle.car_model_id, vehicle.year
        return vehicle.motorcycle_model, vehicle.motorcycle_model_id, vehicle.manufacture_year

    def _recent_inquiries(self, vehicle_type: str, vehicle_ids: List[int]) -> Dict[int, int]:
        column = Inquiry.car_id if vehicle_type == "car" else Inquiry.motorcycle_id
        since = self.now - timedelta(days=settings.ih_demand_window_days)
        rows = (
            self.db.query(column, func.count(Inquiry.id))
            .filter(column.in_(vehicle_ids), Inquiry.created_at >= since)
            .group_by(column)
            .all()
        )
        return {row[0]: row[1] for row in rows}

    def _market_data(self, vehicle_type: str, model_ids: List[int]):
        """Return (sales, listings) as {model_id: [(vehicle_id, year, price)]}."""
        if vehicle_type == "car":
            entity, model_col, year_col, sale_col = Car, Car.car_model_id, Car.year, Sale.car_id
        else:
            entity, model_col, year_col, sale_col = (
                Motorcycle, Motorcycle.motorcycle_model_id, Motorcycle.manufacture_year, Sale.motorcycle_id
            )
        since = self.now - timedelta(days=settings.ih_sales_window_days)
        sales_rows = (
            self.db.query(model_col, entity.id, year_col, Sale.sale_price)
            .join(Sale, sale_col == entity.id)
            .filter(model_col.in_(model_ids), Sale.sale_date >= since, Sale.sale_price > 0)
            .all()
        )
        listing_rows = (
            self.db.query(model_col, entity.id, year_col, entity.selling_price)
            .filter(
                model_col.in_(model_ids),
                entity.status.notin_(OUT_OF_STOCK),
                entity.selling_price > 0,
            )
            .all()
        )

        def group(rows):
            grouped = defaultdict(list)
            for model_id, vehicle_id, year, price in rows:
                grouped[model_id].append((vehicle_id, year, float(price)))
            return grouped

        return group(sales_rows), group(listing_rows)

    # ── Assessment ────────────────────────────────────────────────────────────

    def _assess(self, vehicle_type: str, vehicles: list) -> List[HealthResult]:
        if not vehicles:
            return []

        inquiries = self._recent_inquiries(vehicle_type, [v.id for v in vehicles])
        model_ids = list({self._model_and_year(vehicle_type, v)[1] for v in vehicles})
        sales, listings = self._market_data(vehicle_type, model_ids)

        results = []
        for vehicle in vehicles:
            model, model_id, year = self._model_and_year(vehicle_type, vehicle)
            days = self._days_in_inventory(vehicle)
            recent = inquiries.get(vehicle.id, 0)
            price = float(vehicle.selling_price) if vehicle.selling_price else None
            market, basis = self._market_price(vehicle.id, year, sales[model_id], listings[model_id])
            delta = round((price - market) / market * 100, 1) if price and market else None

            breakdown = HealthBreakdown(
                age=self._age_points(days),
                demand=self._demand_points(recent, days, vehicle.status),
                price=self._price_points(delta),
            )
            score = breakdown.age + breakdown.demand + breakdown.price
            label = self._label(score)
            reserved = vehicle.status == "RESERVED"
            results.append(HealthResult(
                vehicle_id=vehicle.id,
                vehicle_type=vehicle_type,
                make=model.make,
                model=model.model,
                year=year,
                status=vehicle.status,
                health_label=label,
                health_score=score,
                breakdown=breakdown,
                days_in_inventory=days,
                recent_inquiries=recent,
                selling_price=price,
                market_price=round(market, 2) if market else None,
                market_basis=basis,
                market_position_delta=delta,
                urgency="LOW" if reserved else _URGENCY[label],
                suggested_action=self._action(vehicle, label, recent, price, market, delta),
            ))
        return results

    def _days_in_inventory(self, vehicle) -> int:
        start: date = vehicle.purchase_date or vehicle.created_at.date()
        return max((self.now.date() - start).days, 0)

    @staticmethod
    def _market_price(vehicle_id: int, year: int, sales: list, listings: list):
        """Median price of comparable recent sales, else of other vehicles in stock."""
        for basis, rows in (("SALES", sales), ("LISTINGS", listings)):
            prices = [p for vid, y, p in rows if vid != vehicle_id and abs(y - year) <= _YEAR_RANGE]
            if len(prices) >= settings.ih_min_comparables:
                return median(prices), basis
        return None, None

    # ── Signals ───────────────────────────────────────────────────────────────

    @staticmethod
    def _age_points(days: int) -> int:
        if days < settings.ih_fresh_days:
            return 50
        if days < settings.ih_aging_days:
            return 35
        if days < settings.ih_stale_days:
            return 20
        return 0

    @staticmethod
    def _demand_points(recent: int, days: int, status: str) -> int:
        if status == "RESERVED" or recent >= 3:
            return 30
        if recent == 2:
            return 22
        if recent == 1:
            return 15
        # Too new to expect inquiries yet: neutral instead of zero
        return 15 if days < settings.ih_demand_window_days else 0

    @staticmethod
    def _price_points(delta: Optional[float]) -> int:
        if delta is None:
            return 10  # no comparable vehicles: neutral
        if delta <= -5:
            return 20
        if delta <= 5:
            return 15
        if delta <= 15:
            return 7
        return 0

    @staticmethod
    def _label(score: int) -> str:
        if score >= settings.ih_healthy_threshold:
            return HEALTHY
        if score >= settings.ih_at_risk_threshold:
            return AT_RISK
        return STALE

    @staticmethod
    def _action(vehicle, label: str, recent: int, price: Optional[float],
                market: Optional[float], delta: Optional[float]) -> str:
        if vehicle.status == "RESERVED":
            return "Reserved: follow up with the client to complete the sale"
        if price is None:
            return "Set a selling price"
        if label == HEALTHY:
            return "No action needed"
        if vehicle.status != "AVAILABLE":
            status = vehicle.status.lower().replace("_", " ")
            return f"Not available for sale ({status}): resolve this so it can be sold"
        if delta is not None and delta > 5:
            cut = round((price - market) / price * 100)
            action = f"Consider a price reduction of about {cut}% to match similar vehicles"
            if vehicle.purchase_price and market < float(vehicle.purchase_price):
                action += "; this is below the purchase price"
            return action
        if recent == 0:
            return "No recent inquiries: promote the listing or move it to another location"
        return "Clients are interested: follow up on open inquiries"
