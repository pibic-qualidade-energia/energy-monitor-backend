from fastapi import APIRouter

from app.api.v1.endpoints import dashboard, devices, health, measurements

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(devices.router)
api_v1_router.include_router(measurements.router)
api_v1_router.include_router(dashboard.router)
