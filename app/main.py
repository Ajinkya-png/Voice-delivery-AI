import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from prometheus_fastapi_instrumentator import Instrumentator

from app.core.config import settings
from app.core.database import engine
from app.models.database import Base
from app.orchestration.state_manager import StateManager
from app.routers import orders, voice, agents, analytics, monitoring
from app.monitoring.prometheus_metrics import register_metrics

app = FastAPI(
    title="Food Delivery Voice AI",
    version="1.0.0",
    description="Multi-Agent Voice Calling System for Food Delivery",
)

logger = logging.getLogger(__name__)

Instrumentator().instrument(app).expose(app)
register_metrics(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(orders.router, prefix="/api/v1/orders", tags=["Orders"])
app.include_router(voice.router, prefix="/api/v1/voice", tags=["Voice"])
app.include_router(agents.router, prefix="/api/v1/agents", tags=["Agents"])
app.include_router(analytics.router, prefix="/api/v1/analytics", tags=["Analytics"])
app.include_router(monitoring.router, prefix="/api/v1/monitoring", tags=["Monitoring"])


@app.on_event("startup")
async def startup_event():
    # Create DB tables if they don't exist yet
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables created / verified")
    except Exception as e:
        logger.error(f"DB table creation failed: {e}")

    # Initialise in-memory session manager + periodic cleanup task
    await StateManager.initialize()
    logger.info("StateManager initialised")

    logger.info(f"Environment: {settings.ENVIRONMENT}")
    logger.info(f"LLM provider: {settings.LLM_PROVIDER} / {settings.LLM_MODEL}")
    logger.info(f"Public base URL: {settings.PUBLIC_BASE_URL}")
    logger.info("Startup complete")


@app.get("/", tags=["Root"])
async def root():
    return {
        "message": "Food Delivery Voice AI backend running successfully.",
        "environment": settings.ENVIRONMENT,
    }


@app.get("/favicon.ico")
async def favicon():
    return Response(status_code=204)
