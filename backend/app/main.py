"""FastAPI application entry point for TableTap."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .routers import auth, customer, dashboard, menu, owner, tables


def create_application() -> FastAPI:
    """Build and configure the FastAPI application instance."""

    settings = get_settings()

    application = FastAPI(
        title="TableTap API",
        version="0.1.0",
        summary="QR-based restaurant ordering platform backend",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list or ["http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    static_root = Path(__file__).resolve().parent / "static"
    static_root.mkdir(parents=True, exist_ok=True)
    application.mount("/static", StaticFiles(directory=static_root), name="static")

    @application.get("/health")
    async def health_status() -> dict[str, str]:
        """Simple health endpoint for container orchestration checks."""

        return {"status": "healthy"}

    @application.get("/")
    async def root_message() -> dict[str, str]:
        """Root endpoint returning a friendly API identifier."""

        return {"message": "TableTap API"}

    application.include_router(auth.router)
    application.include_router(customer.router)
    application.include_router(dashboard.router)
    application.include_router(menu.router)
    application.include_router(owner.router)
    application.include_router(tables.router)

    return application


app = create_application()
