"""Configuration helpers for the TableTap backend."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from pydantic import Field, ValidationInfo, field_validator
from pydantic_settings import BaseSettings

# Load environment variables from project root and backend-specific files
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(_PROJECT_ROOT / ".env")
load_dotenv(_PROJECT_ROOT / "backend/.env", override=True)


class ApplicationSettings(BaseSettings):
    """Runtime configuration loaded from environment variables."""

    database_url: str = Field(alias="DATABASE_URL")
    google_client_id: str = Field(alias="GOOGLE_CLIENT_ID")
    google_client_secret: str = Field(alias="GOOGLE_CLIENT_SECRET")
    google_redirect_uri: str = Field(alias="GOOGLE_REDIRECT_URI")
    secret_key: str = Field(alias="SECRET_KEY")
    jwt_algorithm: str = Field(alias="JWT_ALGORITHM")
    jwt_expiration_hours: int = Field(alias="JWT_EXPIRATION_HOURS")
    environment: str = Field(alias="ENVIRONMENT")
    debug: bool = Field(alias="DEBUG")
    cors_origins: str = Field(alias="CORS_ORIGINS")
    frontend_base_url: str = Field(alias="FRONTEND_BASE_URL")

    model_config = {
        "extra": "ignore",
    }

    @field_validator(
        "database_url",
        "google_client_id",
        "google_client_secret",
        "google_redirect_uri",
        "secret_key",
        "jwt_algorithm",
        "frontend_base_url",
        "environment",
        "cors_origins",
        mode="after",
    )
    @classmethod
    def _ensure_not_blank(cls, value: str, info: ValidationInfo) -> str:  # type: ignore[override]
        if value is None or not str(value).strip():
            raise ValueError(f"{info.field_name} must be provided and not blank")
        return str(value).strip()

    @property
    def cors_origin_list(self) -> List[str]:
        """Return allowed CORS origins as a cleaned list."""

        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def jwt_settings(self) -> dict[str, str | int]:
        """Expose JWT configuration for token helpers."""

        return {
            "algorithm": self.jwt_algorithm,
            "expiration_hours": self.jwt_expiration_hours,
            "secret_key": self.secret_key,
        }


@lru_cache(maxsize=1)
def get_settings() -> ApplicationSettings:
    """Return cached application settings instance."""

    return ApplicationSettings()  # type: ignore[arg-type]


__all__ = ["ApplicationSettings", "get_settings"]
