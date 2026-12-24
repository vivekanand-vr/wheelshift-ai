"""Similarity API endpoints"""
import logging
from typing import Callable, Dict, List, Literal, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.vehicle_models import AVAILABLE, Car, Motorcycle
from app.schemas.responses import SimilarityResponseSchema
from app.services.collaborative_similarity import CollaborativeSimilarityService
from app.services.content_similarity import ContentSimilarityService
from app.services.hybrid_ranker import HybridRanker
from app.utils.cache import CacheService
from app.utils.db import get_db

logger = logging.getLogger(__name__)
router = APIRouter()

# The handlers are plain `def`, so FastAPI runs them in a thread pool and slow database calls
# do not block other requests. FastAPI also validates the response in that pool, so each handler
# closes its session first: a finished request waiting for a thread must not hold a connection.

# Results are always computed and cached for the largest allowed limit, then cut to the
# requested one, so the cache never depends on which limit was asked for first.
MAX_LIMIT = 50


def _from_cache(
    engine: str, vehicle_type: str, vehicle_id: int, limit: int, db: Session
) -> Optional[dict]:
    """
    Return a cached result with the current price and year of each vehicle, without vehicles
    that are no longer available. None if nothing is left or the source vehicle is gone.
    """
    cached = CacheService.get_similarity(engine, vehicle_type, vehicle_id)
    if not cached:
        return None

    suggestions = cached["suggestions"]
    entity = Car if vehicle_type == "car" else Motorcycle
    year = Car.year if vehicle_type == "car" else Motorcycle.manufacture_year
    try:
        ids = [vehicle_id] + [s["vehicleId"] for s in suggestions]
        rows = db.query(entity.id, entity.status, entity.selling_price, year).filter(entity.id.in_(ids))
        current = {row[0]: row for row in rows}
    except SQLAlchemyError as e:
        logger.warning(f"Could not re-check cached suggestions, serving them as they are: {e}")
    else:
        if vehicle_id not in current:
            return None
        checked = []
        for s in suggestions:
            row = current.get(s["vehicleId"])
            if row and row[1] == AVAILABLE:
                details = {**s["details"], "price": float(row[2] or 0), "year": row[3]}
                checked.append({**s, "details": details})
        suggestions = checked

    if not suggestions:
        return None
    logger.info(f"Returning cached {engine} similarity for {vehicle_type}:{vehicle_id}")
    return {**cached, "suggestions": suggestions[:limit], "cached": True}


def _respond(
    engine: str,
    vehicle_type: str,
    vehicle_id: int,
    limit: int,
    db: Session,
    compute: Callable[[], Tuple[List[Dict], str]],
) -> dict:
    """Serve from the cache, or compute (suggestions, method) and cache them."""
    cached = _from_cache(engine, vehicle_type, vehicle_id, limit, db)
    if cached:
        return cached

    entity = Car if vehicle_type == "car" else Motorcycle
    if db.query(entity.id).filter(entity.id == vehicle_id).first() is None:
        raise HTTPException(
            status_code=404, detail=f"{vehicle_type.capitalize()} {vehicle_id} not found."
        )

    suggestions, method = compute()
    response = {
        "sourceVehicleId": vehicle_id,
        "vehicleType": vehicle_type,
        "suggestions": suggestions,
        "method": method,
        "cached": False,
    }
    if suggestions:
        CacheService.set_similarity(engine, vehicle_type, vehicle_id, response)
    logger.info(
        f"Computed {len(suggestions)} {engine} suggestions for {vehicle_type}:{vehicle_id} "
        f"via '{method}'"
    )
    return {**response, "suggestions": suggestions[:limit]}


def _content(vehicle_type: str, vehicle_id: int, db: Session) -> Tuple[List[Dict], str]:
    service = ContentSimilarityService(db)
    find = service.find_similar_cars if vehicle_type == "car" else service.find_similar_motorcycles
    return find(vehicle_id, limit=MAX_LIMIT), "content"


def _collaborative(vehicle_type: str, vehicle_id: int, db: Session) -> Tuple[List[Dict], str]:
    service = CollaborativeSimilarityService(db)
    find = service.find_similar_cars if vehicle_type == "car" else service.find_similar_motorcycles
    return find(vehicle_id, limit=MAX_LIMIT), "collaborative"


@router.get(
    "/vehicles/similar/content",
    response_model=SimilarityResponseSchema,
    summary="Content-based similarity",
    description="Find similar vehicles based on attributes (make, price, year, etc.)"
)
def get_content_based_similarity(
    vehicleId: int = Query(..., description="Source vehicle ID"),
    type: Literal["car", "motorcycle"] = Query(..., description="Vehicle type"),
    limit: int = Query(10, ge=1, le=MAX_LIMIT, description="Maximum results"),
    db: Session = Depends(get_db)
):
    """Get content-based similar vehicles"""
    try:
        return _respond(
            "content", type, vehicleId, limit, db, lambda: _content(type, vehicleId, db)
        )
    finally:
        db.close()


@router.get(
    "/vehicles/similar/collaborative",
    response_model=SimilarityResponseSchema,
    summary="Collaborative filtering similarity",
    description="Find similar vehicles based on shared client inquiry history"
)
def get_collaborative_similarity(
    vehicleId: int = Query(..., description="Source vehicle ID"),
    type: Literal["car", "motorcycle"] = Query(..., description="Vehicle type"),
    limit: int = Query(10, ge=1, le=MAX_LIMIT, description="Maximum results"),
    db: Session = Depends(get_db)
):
    """Get collaborative-filtering similar vehicles.

    Falls back to content-based similarity when interaction data is insufficient
    (fewer than MIN_INTERACTIONS_THRESHOLD inquiries or MIN_CLIENTS_THRESHOLD clients).
    """
    try:
        result = _respond(
            "collaborative", type, vehicleId, limit, db, lambda: _collaborative(type, vehicleId, db)
        )
        if result["suggestions"]:
            return result

        # The fallback is cached as a content result, which expires sooner
        logger.info(f"Collaborative fallback to content-based for {type}:{vehicleId}")
        return _respond(
            "content", type, vehicleId, limit, db, lambda: _content(type, vehicleId, db)
        )
    finally:
        db.close()


@router.get(
    "/vehicles/similar",
    response_model=SimilarityResponseSchema,
    summary="Vehicle similarity (hybrid)",
    description="Find similar vehicles using hybrid approach (60% content + 40% collaborative)"
)
def get_similar_vehicles(
    vehicleId: int = Query(..., description="Source vehicle ID"),
    type: Literal["car", "motorcycle"] = Query(..., description="Vehicle type"),
    limit: int = Query(10, ge=1, le=MAX_LIMIT, description="Maximum results"),
    db: Session = Depends(get_db)
):
    """Get similar vehicles using hybrid ranking (content-based + collaborative filtering)."""
    ranker = HybridRanker(db)
    find = ranker.find_similar_cars if type == "car" else ranker.find_similar_motorcycles
    try:
        return _respond(
            "hybrid", type, vehicleId, limit, db, lambda: find(vehicleId, limit=MAX_LIMIT)
        )
    finally:
        db.close()
