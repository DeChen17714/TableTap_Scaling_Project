"""Route modules for the TableTap API."""

from fastapi import APIRouter

from . import auth, customer, dashboard, menu, owner, tables

api_router = APIRouter()
"""Root router placeholder for future route registrations."""

__all__ = [
    "api_router",
    "auth",
    "customer",
    "dashboard",
    "menu",
    "owner",
    "tables",
]
