"""Authentication helpers for Google OAuth flow and JWT handling."""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict
from urllib.parse import urlencode

from jose import JWTError, jwt

from .config import get_settings

GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_SCOPES = "openid email profile"


def build_google_authorization_url(state: str) -> str:
    """Construct the Google OAuth consent URL for the configured client."""

    settings = get_settings()
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": GOOGLE_SCOPES,
        "access_type": "offline",
        "include_granted_scopes": "true",
        "prompt": "consent",
        "state": state,
    }
    return f"{GOOGLE_AUTH_ENDPOINT}?{urlencode(params)}"


def generate_oauth_state() -> str:
    """Return a cryptographically secure OAuth state string."""

    return secrets.token_urlsafe(32)


def create_access_token(
    restaurant_id: uuid.UUID,
    restaurant_name: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Generate a signed JWT encapsulating the restaurant identity."""

    settings = get_settings()
    expiration_window = expires_delta or timedelta(hours=settings.jwt_expiration_hours)
    expiration_timestamp = datetime.now(timezone.utc) + expiration_window

    payload: Dict[str, Any] = {
        "sub": str(restaurant_id),
        "restaurant_id": str(restaurant_id),
        "restaurant_name": restaurant_name,
        "exp": expiration_timestamp,
    }
    token = jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)
    return token


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decode a JWT and return its claims, raising on invalid tokens."""

    settings = get_settings()
    try:
        return jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except JWTError as exc:
        raise ValueError("Invalid or expired access token") from exc


__all__ = [
    "build_google_authorization_url",
    "generate_oauth_state",
    "create_access_token",
    "decode_access_token",
]
