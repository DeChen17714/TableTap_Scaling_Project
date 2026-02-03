"""Common FastAPI dependency helpers for TableTap."""

from __future__ import annotations

import uuid
from typing import Final

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from .auth import decode_access_token
from .database import get_db
from .models import Restaurant

BEARER_PREFIX: Final[str] = "bearer"


def _extract_bearer_token(authorization_header: str | None) -> str:
    """Parse the Authorization header and return the bearer token."""

    if not authorization_header:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing",
        )

    scheme, _, token = authorization_header.partition(" ")
    if scheme.lower() != BEARER_PREFIX or not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization scheme",
        )
    return token.strip()


def require_authenticated_restaurant(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Restaurant:
    """Validate the bearer token and return the associated restaurant."""

    token = _extract_bearer_token(authorization)
    try:
        claims = decode_access_token(token)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        ) from exc

    restaurant_identifier = claims.get("restaurant_id") or claims.get("sub")
    if not restaurant_identifier:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing restaurant context",
        )

    try:
        restaurant_uuid = uuid.UUID(str(restaurant_identifier))
    except ValueError as exc:  # pragma: no cover - defensive guard
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed restaurant identifier",
        ) from exc

    restaurant = db.get(Restaurant, restaurant_uuid)
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Owner profile unavailable",
        )

    return restaurant


__all__ = ["require_authenticated_restaurant"]
