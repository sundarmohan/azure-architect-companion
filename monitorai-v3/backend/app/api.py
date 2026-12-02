from fastapi import APIRouter, Request

from app import __version__
from app.identity import router as identity_router
from app.administration import router as administration_router


router = APIRouter(prefix="/api/v3")
router.include_router(identity_router)
router.include_router(administration_router)


@router.get("/system/info", tags=["system"])
async def system_info(request: Request) -> dict[str, object]:
    identity_configured = request.app.state.identity_verifier is not None or request.app.state.settings.local_auth
    cloud_enabled = request.app.state.settings.enable_cloud_module
    return {
        "product": "MonitorAI",
        "api_version": "v3",
        "build_version": __version__,
        "capabilities": {
            "identity": identity_configured,
            "tenant_authorization": identity_configured,
            "durable_jobs": "inventory_sync" if cloud_enabled else "foundation_only",
            "cloud_inventory": identity_configured and cloud_enabled,
        },
    }

