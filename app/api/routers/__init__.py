"""Routers de la API organizados por módulo"""

from app.api.routers.auth import router as auth
from app.api.routers.users import router as users
from app.api.routers.health import router as health
from app.api.routers.well_known import router as well_known

__all__ = [
    "auth",
    "users",
    "health",
    "well_known"
]
