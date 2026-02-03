"""Owner-facing profile management endpoints."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import require_authenticated_restaurant
from ..models import Restaurant
from ..schemas import OwnerProfileResponse, OwnerProfileUpdate

router = APIRouter(prefix="/api/owner", tags=["owner"])


def _serialize_owner_profile(restaurant: Restaurant) -> OwnerProfileResponse:
    """Convert a Restaurant ORM model into a response DTO."""

    return OwnerProfileResponse(
        id=str(restaurant.id),
        name=restaurant.name,
        email=restaurant.email,
        contact_email=restaurant.contact_email or restaurant.email,
        logo_url=restaurant.logo_url,
        profile_completed=bool(restaurant.profile_completed),
    )


@router.get("/profile", response_model=OwnerProfileResponse)
async def read_owner_profile(
    restaurant: Restaurant = Depends(require_authenticated_restaurant),
) -> OwnerProfileResponse:
    """Return the authenticated owner's profile details."""

    return _serialize_owner_profile(restaurant)


@router.put("/profile", response_model=OwnerProfileResponse)
async def update_owner_profile(
    profile_update: OwnerProfileUpdate,
    restaurant: Restaurant = Depends(require_authenticated_restaurant),
    db: Session = Depends(get_db),
) -> OwnerProfileResponse:
    """Persist owner profile changes and mark the profile as complete."""

    restaurant.name = profile_update.name.strip()
    restaurant.contact_email = profile_update.contact_email
    restaurant.email = profile_update.contact_email
    restaurant.logo_url = profile_update.logo_url.strip() if profile_update.logo_url else None
    restaurant.profile_completed = True
    restaurant.updated_at = datetime.utcnow()

    db.add(restaurant)
    db.commit()
    db.refresh(restaurant)

    return _serialize_owner_profile(restaurant)


__all__ = ["router", "read_owner_profile", "update_owner_profile"]
