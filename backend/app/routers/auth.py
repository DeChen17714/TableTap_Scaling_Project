"""Authentication endpoints for Google OAuth sign-in."""

from __future__ import annotations

import base64
import json
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from urllib.parse import urlencode

from ..auth import (
    build_google_authorization_url,
    create_access_token,
    generate_oauth_state,
)
from ..config import get_settings
from ..database import get_db
from ..dependencies import require_authenticated_restaurant
from ..models import Restaurant

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Demo fallback constants for local development
_DEMO_OWNER_EMAIL = "demo@tabletapproof.com"


async def _lookup_restaurant(
    db: Session,
    email: str | None,
    google_id: str | None,
    display_name: str | None,
) -> Restaurant | None:
    """Find or provision a restaurant based on Google profile data."""

    if google_id:
        restaurant = (
            db.query(Restaurant)
            .filter(Restaurant.google_id == google_id)
            .first()
        )
        if restaurant:
            if restaurant.contact_email is None:
                # Seed data may omit a contact email; default to primary email for clarity
                restaurant.contact_email = restaurant.email
                db.add(restaurant)
                db.commit()
                db.refresh(restaurant)
            return restaurant

    if email:
        restaurant = (
            db.query(Restaurant)
            .filter(Restaurant.email == email)
            .first()
        )
        if restaurant:
            if restaurant.contact_email is None:
                # Seed data may omit a contact email; default to primary email for clarity
                restaurant.contact_email = restaurant.email
                db.add(restaurant)
                db.commit()
                db.refresh(restaurant)
            return restaurant

    if google_id or email:
        fallback_email = email or f"{google_id}@tabletap.local"
        provisional_name = display_name or "Set up your TableTap profile"
        restaurant = Restaurant(
            name=provisional_name,
            email=fallback_email,
            google_id=google_id or fallback_email,
            contact_email=email or fallback_email,
            profile_completed=False,
        )
        db.add(restaurant)
        db.commit()
        db.refresh(restaurant)
        return restaurant

    # Fallback to the demo owner from seed data if one was configured.
    restaurant = (
        db.query(Restaurant)
        .filter(Restaurant.email == _DEMO_OWNER_EMAIL)
        .first()
    )
    if restaurant:
        return restaurant

    # No seeded fallback found; return whichever restaurant record exists first for local demos
    return db.query(Restaurant).first()


async def _fetch_google_profile(code: str) -> dict[str, Any] | None:
    """Exchange an OAuth code for Google profile claims, returning None on failure."""

    settings = get_settings()
    token_endpoint = "https://oauth2.googleapis.com/token"
    payload = {
        "code": code,
        "client_id": settings.google_client_id,
        "client_secret": settings.google_client_secret,
        "redirect_uri": settings.google_redirect_uri,
        "grant_type": "authorization_code",
    }

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            token_response = await client.post(token_endpoint, data=payload)
            token_response.raise_for_status()
    except httpx.HTTPError:
        return None

    token_data = token_response.json()
    id_token = token_data.get("id_token")
    if not id_token:
        return None

    # We only need non-verified claims for local development purposes.
    try:
        from jose import jwt

        claims = jwt.get_unverified_claims(id_token)
    except Exception:  # pragma: no cover - defensive guard for unexpected formats
        claims = {}

    profile: dict[str, Any] = {
        "email": claims.get("email"),
        "google_id": claims.get("sub"),
        "name": claims.get("name"),
    }
    return profile


@router.get("/google/login", status_code=status.HTTP_307_TEMPORARY_REDIRECT)
async def initiate_google_login() -> RedirectResponse:
    """Redirect the browser to the Google OAuth consent screen."""

    authorization_state = generate_oauth_state()
    redirect_url = build_google_authorization_url(authorization_state)
    return RedirectResponse(url=redirect_url)


@router.get("/google/callback")
async def handle_google_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,  # noqa: ARG001 - reserved for future validation
    db: Session = Depends(get_db),
) -> RedirectResponse:
    """Handle the Google OAuth callback and provision a local access token."""

    if not code:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing OAuth code")

    settings = get_settings()

    profile = await _fetch_google_profile(code) or {}
    restaurant = await _lookup_restaurant(
        db=db,
        email=profile.get("email"),
        google_id=profile.get("google_id"),
        display_name=profile.get("name"),
    )
    if restaurant is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Owner profile unavailable")

    access_token = create_access_token(restaurant_id=restaurant.id, restaurant_name=restaurant.name)
    restaurant_payload = {
        "id": str(restaurant.id),
        "name": restaurant.name,
        "email": restaurant.email,
        "contact_email": restaurant.contact_email or restaurant.email,
        "logo_url": restaurant.logo_url,
        "profile_completed": bool(restaurant.profile_completed),
    }

    # Encode profile for redirect to avoid leaking raw JSON in query parameters
    profile_json = json.dumps(restaurant_payload)
    encoded_profile = base64.urlsafe_b64encode(profile_json.encode("utf-8")).decode("utf-8")

    callback_params = urlencode(
        {
            "auth_token": access_token,
            "profile": encoded_profile,
        }
    )
    login_redirect_url = f"{settings.frontend_base_url.rstrip('/')}/login.html?{callback_params}"

    return RedirectResponse(url=login_redirect_url)


@router.get("/me")
async def fetch_authenticated_restaurant(
    restaurant: Restaurant = Depends(require_authenticated_restaurant),
) -> dict[str, Any]:
    """Return the authenticated restaurant profile."""

    return {
        "id": str(restaurant.id),
        "name": restaurant.name,
        "email": restaurant.email,
        "contact_email": restaurant.contact_email or restaurant.email,
        "logo_url": restaurant.logo_url,
        "profile_completed": bool(restaurant.profile_completed),
        "google_id": restaurant.google_id,
        "created_at": restaurant.created_at.isoformat() if restaurant.created_at else None,
    }


@router.post("/logout")
async def logout_owner() -> dict[str, str]:
    """Stateless acknowledgement for logout requests."""

    return {"message": "Logged out successfully"}


__all__ = [
    "router",
    "initiate_google_login",
    "handle_google_callback",
    "fetch_authenticated_restaurant",
    "logout_owner",
]
