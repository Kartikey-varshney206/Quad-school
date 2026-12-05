from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from backend.api.routes_approach import router as approach_router
from backend.api.routes_assistant import router as assistant_router
from backend.api.routes_hook import router as hook_router
from backend.api.routes_incidents import router as incidents_router
from backend.api.routes_user import router as user_router
from backend.core.config import settings
from backend.core.rate_limit import limiter
from backend.services.hookguard.video.preprocess import prewarm_video_models


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    prewarm_video_models()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="FraudShield AI API",
        version="0.1.0",
        description="Hook-first AI scam, deepfake, and social-engineering detection backend.",
        lifespan=_lifespan,
    )
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/", tags=["System"])
    async def root() -> dict:
        return {
            "service": "FraudShield AI Backend",
            "status": "running",
            "health": "/api/health",
            "docs": "/docs",
        }

    @app.get("/api/health", tags=["System"])
    async def healthcheck() -> dict:
        return {
            "status": "ok",
            "app_env": settings.app_env,
            "storage_backend": "sqlite",
            "nvidia_configured": settings.nvidia_configured,
            "nvidia_model": settings.nvidia_llm_model if settings.nvidia_configured else None,
            "elevenlabs_configured": bool(settings.elevenlabs_api_key.strip()),
            "ocr_engine": settings.ocr_engine,
            "model_device": settings.model_device,
        }

    app.include_router(hook_router)
    app.include_router(approach_router)
    app.include_router(incidents_router)
    app.include_router(assistant_router)
    app.include_router(user_router)
    return app


app = create_app()
