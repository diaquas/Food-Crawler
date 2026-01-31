"""FastAPI application factory."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import structlog

from src.api.routes import router
from src.api.routes_scraper import router as scraper_router
from src.core.config import settings

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info(
        "Starting Food Delivery Comparison API",
        version="0.1.0",
        environment=settings.environment,
    )
    yield
    # Shutdown
    logger.info("Shutting down Food Delivery Comparison API")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Food Delivery Comparison API",
        description="""
        Compare food delivery prices across multiple platforms.

        This API allows you to:
        - Search for restaurants across DoorDash, Uber Eats, Grubhub, and Seamless
        - Compare prices, fees, and delivery times
        - Find the best deals for your orders

        Like Expedia, but for food delivery!
        """,
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # Configure CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include routers
    app.include_router(router, prefix="/api/v1")
    app.include_router(scraper_router, prefix="/api/v1")

    @app.get("/health")
    async def health_check():
        """Health check endpoint."""
        return {"status": "healthy", "version": "0.1.0"}

    return app


# Create default app instance
app = create_app()
