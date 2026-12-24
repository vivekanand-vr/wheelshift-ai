"""Inventory health API endpoints"""
import logging
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.schemas.responses import (
    HealthBreakdownSchema,
    HealthSummarySchema,
    InventoryHealthListSchema,
    InventoryHealthSchema,
)
from app.services.inventory_health import OUT_OF_STOCK, HealthResult, InventoryHealthService
from app.utils.db import get_db

logger = logging.getLogger(__name__)
router = APIRouter()


def _to_schema(result: HealthResult) -> InventoryHealthSchema:
    return InventoryHealthSchema(
        vehicleId=result.vehicle_id,
        vehicleType=result.vehicle_type,
        make=result.make,
        model=result.model,
        year=result.year,
        status=result.status,
        healthLabel=result.health_label,
        healthScore=result.health_score,
        breakdown=HealthBreakdownSchema(
            age=result.breakdown.age,
            demand=result.breakdown.demand,
            price=result.breakdown.price,
        ),
        daysInInventory=result.days_in_inventory,
        recentInquiries=result.recent_inquiries,
        sellingPrice=result.selling_price,
        marketPrice=result.market_price,
        marketBasis=result.market_basis,
        marketPositionDelta=result.market_position_delta,
        urgency=result.urgency,
        suggestedAction=result.suggested_action,
    )


# Plain `def` handlers: FastAPI runs them in a thread pool, so the database calls
# do not block other requests. Results are not cached because they are cheap to compute.

@router.get(
    "/inventory/health",
    response_model=InventoryHealthListSchema,
    summary="Health of the whole inventory",
    description="Every vehicle in stock with its health label, worst first, plus totals per label.",
)
def list_inventory_health(
    type: Literal["car", "motorcycle"] = Query(..., description="Vehicle type"),
    label: Optional[Literal["HEALTHY", "AT_RISK", "STALE"]] = Query(None, description="Only this label"),
    limit: int = Query(20, ge=1, le=100, description="Maximum results"),
    offset: int = Query(0, ge=0, description="Results to skip"),
    db: Session = Depends(get_db),
):
    results = InventoryHealthService(db).assess_inventory(type)
    db.close()  # release the connection before response validation, see similarity.py
    labels = [r.health_label for r in results]
    selected = [r for r in results if label is None or r.health_label == label]
    logger.info(f"Inventory health: {len(results)} {type}s assessed, {len(selected)} selected")

    return InventoryHealthListSchema(
        vehicleType=type,
        summary=HealthSummarySchema(
            total=len(results),
            healthy=labels.count("HEALTHY"),
            atRisk=labels.count("AT_RISK"),
            stale=labels.count("STALE"),
        ),
        totalMatching=len(selected),
        vehicles=[_to_schema(r) for r in selected[offset:offset + limit]],
    )


@router.get(
    "/inventory/health/{vehicleId}",
    response_model=InventoryHealthSchema,
    summary="Health of one vehicle",
    description="404 if the vehicle does not exist, 409 if it is sold or exported.",
)
def get_inventory_health(
    vehicleId: int = Path(..., description="Vehicle ID"),
    type: Literal["car", "motorcycle"] = Query(..., description="Vehicle type"),
    db: Session = Depends(get_db),
):
    service = InventoryHealthService(db)
    vehicle = service.get_vehicle(type, vehicleId)
    if vehicle is None:
        raise HTTPException(status_code=404, detail=f"{type.capitalize()} {vehicleId} not found.")
    if vehicle.status in OUT_OF_STOCK:
        raise HTTPException(
            status_code=409,
            detail=f"{type.capitalize()} {vehicleId} is not in stock ({vehicle.status}).",
        )
    result = service.assess_one(type, vehicle)
    db.close()  # release the connection before response validation, see similarity.py
    return _to_schema(result)
