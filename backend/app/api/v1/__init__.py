from fastapi import APIRouter

from app.api.v1 import (
    admin_catalog,
    admin_channels,
    admin_downloads,
    admin_playlists,
    admin_profiles,
    admin_system,
    auth,
    health,
    me,
    media,
)

router = APIRouter(prefix="/api/v1")
for module in (
    health,
    auth,
    me,
    media,
    admin_downloads,
    admin_catalog,
    admin_profiles,
    admin_playlists,
    admin_channels,
    admin_system,
):
    router.include_router(module.router)
