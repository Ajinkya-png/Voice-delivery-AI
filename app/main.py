import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from app.core.config import settings
from app.orchestration.state_manager import StateManager
from app.routers import orders, voice, agents, analytics, monitoring
from app.monitoring.prometheus_metrics import register_metrics

print("🚨 ACTUALLY LOADED PUBLIC_BASE_URL =", settings.PUBLIC_BASE_URL)

app = FastAPI(
    title="Food Delivery Voice AI",
    version="1.0.0",
    description="Multi-Agent Voice Calling System for Food Delivery",
)

logger = logging.getLogger(__name__)
logger.info("^^^^^^^^^^^^^^^^ Starting Food Delivery Voice AI backend...")

Instrumentator().instrument(app).expose(app)
register_metrics(app)

@app.on_event("startup")
async def startup_event():
    logger.info("********* Database initialized.*********")
    logger.info("====== Prometheus metrics ready.=======")
    logger.info(f"!!!!!! Environment: {settings.ENVIRONMENT}")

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

@app.get("/", tags=["Root"])
async def root():
    return {
        "message": "Food Delivery Voice AI backend running successfully.",
        "environment": settings.ENVIRONMENT,
    }

from fastapi.responses import Response

@app.get("/favicon.ico")
async def favicon():
    return Response(status_code=204)


print("***** REGISTERED ROUTES:*****")
for route in app.routes:
    if hasattr(route, "methods"):
        print("=>", route.path, route.methods)
    else:
        print("=>", route.path, "WEBSOCKET")

@app.on_event("startup")
async def startup_event():
    await StateManager.initialize()
    logger.info("<====== StateManager initialized ======>")
    
    logger.info("<----- Database initialized. ----->")
    logger.info("<<<<<<< Prometheus metrics ready. >>>>>>>")
    logger.info(f"@@@@@@@@@ Environment: @@@@@@@@@ {settings.ENVIRONMENT}")
