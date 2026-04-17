"""
GigShield Backend — FastAPI Application Entry Point

This is the main application that assembles all API routers and configures
CORS, middleware, and the startup sequence (ML model training + DB seeding).
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.risk import router as risk_router
from app.api.policy import router as policy_router
from app.api.claims import router as claims_router
from app.api.weather import router as weather_router
from app.api.admin import router as admin_router

logger = logging.getLogger("gigshield")


# ---------------------------------------------------------------------------
# Lifespan: runs once at startup and once at shutdown
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup:
      1. Create MongoDB indexes
      2. Seed demo workers if the DB is empty
    Shutdown:
      (nothing special needed)
    """
    from app.services.store import ensure_indexes, seed_data
    from app.services.admin_auth import seed_default_admin

    logger.info("Creating MongoDB indexes ...")
    ensure_indexes()

    logger.info("Seeding demo data if DB is fresh ...")
    seed_data()

    logger.info("Seeding default admin account ...")
    seed_default_admin()

    logger.info("GigShield API ready.")
    yield
    logger.info("GigShield API shutting down.")


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""

    app = FastAPI(
        title="GigShield API",
        description=(
            "AI-powered parametric insurance backend for gig delivery workers. "
            "Provides risk assessment, premium calculation, fraud detection, "
            "claims processing, and weather monitoring.  "
            "Backed by MongoDB for persistent storage."
        ),
        version="2.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # ── CORS ──
    # Allow the React frontend (Vercel, dev server, or any origin) to call the API.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",  # Vite dev server
            "http://localhost:3000",  # Alternative dev port
            "https://gig-shield-six.vercel.app",  # Production Vercel
            "*",  # Allow all in demo mode
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Register routers ──
    app.include_router(auth_router)
    app.include_router(risk_router)
    app.include_router(policy_router)
    app.include_router(claims_router)
    app.include_router(weather_router)
    app.include_router(admin_router)

    # ── Health check ──
    @app.get("/health", tags=["System"])
    def health_check():
        """Health check endpoint for Docker and load balancers."""
        return {
            "status": "healthy",
            "service": "gigshield-api",
            "version": "2.0.0",
            "database": "MongoDB",
            "ml_models": {
                "risk_assessment": "GradientBoostingClassifier (trained)",
                "premium_pricing": "LinearRegression (trained)",
                "fraud_detection": "RandomForestClassifier (trained)",
            },
        }

    @app.get("/db-status", tags=["System"])
    def database_status():
        """Check MongoDB connection status."""
        from app.services.store import _mongo_available, client, DB_NAME

        is_connected = _mongo_available()

        if is_connected:
            try:
                server_info = client.server_info()
                return {
                    "status": "connected",
                    "database": DB_NAME,
                    "mongodb_version": server_info.get("version", "unknown"),
                    "connection": "MongoDB Atlas" if "mongodb.net" in str(client.address) else "Local MongoDB",
                }
            except Exception as e:
                return {"status": "error", "database": DB_NAME, "error": str(e)}
        else:
            return {
                "status": "disconnected",
                "database": DB_NAME,
                "message": "Using in-memory fallback storage",
            }

    @app.get("/", tags=["System"])
    def root():
        """Root endpoint with API info."""
        return {
            "service": "GigShield API",
            "version": "2.0.0",
            "database": "MongoDB",
            "docs": "/docs",
            "health": "/health",
        }

    return app


# Create the application instance
app = create_app()
