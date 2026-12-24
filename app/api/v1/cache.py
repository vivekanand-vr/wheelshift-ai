"""Cache invalidation endpoints, for the backend to call after a change"""
from typing import Literal

from fastapi import APIRouter, HTTPException, Path, Query

from app.utils.cache import CacheService

router = APIRouter()


def _require(success: bool) -> None:
    if not success:
        raise HTTPException(status_code=503, detail="Cache is not available.")


@router.delete(
    "/cache/vehicles/{vehicleId}",
    status_code=204,
    summary="Forget cached suggestions of a vehicle",
    description="Call after changing a vehicle's price or model. Succeeds if nothing was cached.",
)
def invalidate_vehicle(
    vehicleId: int = Path(..., description="Vehicle ID"),
    type: Literal["car", "motorcycle"] = Query(..., description="Vehicle type"),
):
    _require(CacheService.invalidate_similarity(type, vehicleId))


@router.delete(
    "/cache/inquiries/{inquiryId}",
    status_code=204,
    summary="Forget the cached score of an inquiry",
    description="Call after changing an inquiry. Succeeds if nothing was cached.",
)
def invalidate_inquiry(inquiryId: int = Path(..., description="Inquiry ID")):
    _require(CacheService.invalidate_lead_score(inquiryId))
