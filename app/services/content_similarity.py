"""Content-based similarity engine"""
import logging
from typing import Dict, List

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.models.vehicle_models import AVAILABLE, Car, Motorcycle

logger = logging.getLogger(__name__)
settings = get_settings()

# Candidates compared per request, those closest in price first
_MAX_CANDIDATES = 500

# Differences at which year and mileage no longer count as similar
_YEAR_RANGE = 10
_MILEAGE_RANGE_KM = 100_000


class ContentSimilarityService:
    """
    Compares vehicles attribute by attribute.

    Each attribute gives a similarity from 0 to 1: the relative distance for price, year and
    mileage, and equal or not for brand, body type, fuel and transmission. The score is their
    average, weighted with the weight_* settings.
    """
    
    def __init__(self, db: Session):
        self.db = db
    
    def find_similar_cars(
        self,
        car_id: int,
        limit: int = 10
    ) -> List[Dict]:
        """
        Find similar cars that are available, based on content features
        
        Args:
            car_id: Source car ID
            limit: Maximum number of similar cars to return
            
        Returns:
            List of similar cars with scores and reasons
        """
        return self._find_similar(Car, Car.car_model, car_id, limit)
    
    def find_similar_motorcycles(
        self,
        motorcycle_id: int,
        limit: int = 10
    ) -> List[Dict]:
        """Find similar motorcycles based on content features"""
        return self._find_similar(Motorcycle, Motorcycle.motorcycle_model, motorcycle_id, limit)
    
    def _find_similar(self, entity, model_relation, vehicle_id: int, limit: int) -> List[Dict]:
        # Loading the model in the same query avoids one query per vehicle
        query = self.db.query(entity).options(joinedload(model_relation, innerjoin=True))
        
        source_vehicle = query.filter(entity.id == vehicle_id).first()
        if source_vehicle is None:
            logger.warning(f"{entity.__name__} {vehicle_id} not found")
            return []
        source = self._attributes(source_vehicle)
        
        candidates = query.filter(
            entity.id != vehicle_id,
            entity.status == AVAILABLE
        )
        if source["price"]:
            band = source["price"] * settings.price_band_percentage
            candidates = candidates.filter(
                entity.selling_price >= source["price"] - band,
                entity.selling_price <= source["price"] + band
            ).order_by(func.abs(entity.selling_price - source["price"]), entity.id)
        else:
            candidates = candidates.order_by(entity.id)
        
        results = []
        for vehicle in candidates.limit(_MAX_CANDIDATES):
            candidate = self._attributes(vehicle)
            results.append({
                "vehicleId": vehicle.id,
                "score": self._score(source, candidate),
                "reason": ", ".join(self._generate_reasons(source, candidate)),
                "details": {
                    "make": candidate["make"],
                    "model": candidate["model"],
                    "year": candidate["year"],
                    "price": candidate["price"],
                }
            })
        
        # Stable sort: equal scores stay ordered by price difference
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:limit]
    
    @staticmethod
    def _attributes(vehicle) -> Dict:
        """Attributes used for the comparison, with the same names for cars and motorcycles"""
        if isinstance(vehicle, Car):
            model, year, body_type = vehicle.car_model, vehicle.year, vehicle.car_model.body_type
        else:
            model = vehicle.motorcycle_model
            year, body_type = vehicle.manufacture_year, model.vehicle_type
        return {
            "make": model.make,
            "model": model.model,
            "year": year,
            "price": float(vehicle.selling_price) if vehicle.selling_price else 0.0,
            "mileage": vehicle.mileage_km,
            "body_type": body_type,
            "fuel_type": model.fuel_type,
            "transmission": model.transmission_type,
        }
    
    @staticmethod
    def _score(source: Dict, candidate: Dict) -> float:
        """
        Weighted average of the attribute similarities, from 0 to 1.
        
        Attributes unknown for the source are left out. Attributes unknown only for the
        candidate count as different.
        """
        def closeness(name: str, value_range: float) -> float:
            if candidate[name] is None or value_range <= 0:
                return 0.0
            return max(1 - abs(source[name] - candidate[name]) / value_range, 0.0)
        
        def same(name: str) -> float:
            return float(source[name].strip().lower() == (candidate[name] or "").strip().lower())
        
        parts = []
        if source["price"]:
            price_range = source["price"] * settings.price_band_percentage
            parts.append((settings.weight_price, closeness("price", price_range)))
        if source["year"] is not None:
            parts.append((settings.weight_year, closeness("year", _YEAR_RANGE)))
        if source["mileage"] is not None:
            parts.append((settings.weight_mileage, closeness("mileage", _MILEAGE_RANGE_KM)))
        for name, weight in (
            ("make", settings.weight_brand),
            ("body_type", settings.weight_body_type),
            ("fuel_type", settings.weight_fuel_type),
            ("transmission", settings.weight_transmission),
        ):
            if source[name]:
                parts.append((weight, same(name)))
        
        total_weight = sum(weight for weight, _ in parts)
        if total_weight <= 0:
            return 0.0
        return round(min(sum(weight * value for weight, value in parts) / total_weight, 1.0), 4)
    
    @staticmethod
    def _generate_reasons(source: Dict, candidate: Dict) -> List[str]:
        """Generate human-readable reasons for similarity"""
        reasons = []
        
        # Same brand/make
        if source["make"].lower() == candidate["make"].lower():
            reasons.append("same brand")
        
        # Similar price
        if source["price"] and candidate["price"]:
            price_diff_pct = abs(source["price"] - candidate["price"]) / source["price"]
            if price_diff_pct < 0.05:
                reasons.append("similar price")
            elif price_diff_pct < 0.10:
                reasons.append("nearby price")
        
        # Same body/vehicle type
        if source["body_type"] and source["body_type"] == candidate["body_type"]:
            reasons.append(f"same {source['body_type'].lower()} type")
        
        # Similar year
        year_diff = abs(source["year"] - candidate["year"])
        if year_diff <= 1:
            reasons.append("same model year")
        elif year_diff <= 3:
            reasons.append("recent model")
        
        # Same fuel type
        if source["fuel_type"] and source["fuel_type"] == candidate["fuel_type"]:
            reasons.append(f"{source['fuel_type'].lower()} fuel")
        
        return reasons or ["similar segment"]
