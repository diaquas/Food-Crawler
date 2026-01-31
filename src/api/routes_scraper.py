"""Scraper-based API routes for real data from delivery platforms."""

from typing import List, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
import structlog
import asyncio

from src.models import Platform, Location, SearchQuery
from src.scrapers import ScraperOrchestrator

logger = structlog.get_logger()

router = APIRouter(prefix="/scrape", tags=["scraper"])


class ScrapeRequest(BaseModel):
    """Request body for scraper-based search."""

    address: str = Field(..., description="Street address")
    city: str = Field(..., description="City")
    state: str = Field(..., description="State abbreviation")
    zip_code: str = Field(..., description="ZIP code")

    query: Optional[str] = Field(None, description="Search query (restaurant name, cuisine)")

    platforms: List[str] = Field(
        default=[],
        description="Platforms to scrape. Empty = all platforms. Options: doordash, uber_eats, grubhub, seamless"
    )

    headless: bool = Field(
        default=True,
        description="Run browser in headless mode (faster but can't see what's happening)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "address": "350 5th Ave",
                "city": "New York",
                "state": "NY",
                "zip_code": "10118",
                "query": "pizza",
                "platforms": ["doordash", "uber_eats"],
                "headless": True,
            }
        }


class ScrapeResponse(BaseModel):
    """Response from scraper-based search."""

    success: bool
    total_restaurants: int
    platforms_searched: int
    platforms_succeeded: int
    search_time_ms: float
    matched_restaurants: List[dict]
    unmatched_restaurants: List[dict]
    errors: List[dict] = []


@router.post("/search", response_model=ScrapeResponse)
async def scrape_restaurants(request: ScrapeRequest):
    """
    Scrape restaurants from delivery platforms using browser automation.

    This endpoint launches real browsers to scrape DoorDash, Uber Eats,
    Grubhub, and Seamless. It's slower than the API-based search but
    returns real, current data.

    Note: This may take 30-60 seconds to complete as it needs to
    load pages and wait for content.
    """
    try:
        # Parse platforms
        platforms = None
        if request.platforms:
            platform_map = {
                "doordash": Platform.DOORDASH,
                "uber_eats": Platform.UBER_EATS,
                "grubhub": Platform.GRUBHUB,
                "seamless": Platform.SEAMLESS,
            }
            platforms = [
                platform_map[p.lower()]
                for p in request.platforms
                if p.lower() in platform_map
            ]

        # Create location
        location = Location(
            address=request.address,
            city=request.city,
            state=request.state,
            zip_code=request.zip_code,
        )

        # Run scraper
        orchestrator = ScraperOrchestrator(
            platforms=platforms,
            headless=request.headless,
            timeout=60000,
        )

        logger.info(
            "Starting scrape request",
            address=request.address,
            query=request.query,
            platforms=[p.value for p in (platforms or orchestrator.platforms)],
        )

        result = await orchestrator.search(location, request.query)

        # Format matched restaurants
        matched = []
        for match in result.matched_restaurants:
            platforms_data = {}
            for platform, restaurant in match.platforms.items():
                platforms_data[platform.value] = {
                    "id": restaurant.id,
                    "name": restaurant.name,
                    "delivery_fee": restaurant.delivery_fee,
                    "delivery_time_min": restaurant.delivery_time_min,
                    "delivery_time_max": restaurant.delivery_time_max,
                    "rating": restaurant.rating,
                    "review_count": restaurant.review_count,
                    "platform_url": restaurant.platform_url,
                    "promotions": restaurant.promotions,
                    "has_free_delivery": restaurant.has_free_delivery,
                }

            matched.append({
                "canonical_name": match.canonical_name,
                "cuisine_types": match.cuisine_types,
                "platform_count": match.platform_count,
                "platforms": platforms_data,
                "best_price_platform": match.best_price_platform.value if match.best_price_platform else None,
                "best_delivery_time_platform": match.best_delivery_time_platform.value if match.best_delivery_time_platform else None,
                "match_confidence": match.match_confidence,
            })

        # Format unmatched restaurants
        unmatched = []
        for restaurant in result.unmatched_restaurants:
            unmatched.append({
                "id": restaurant.id,
                "platform": restaurant.platform.value,
                "name": restaurant.name,
                "delivery_fee": restaurant.delivery_fee,
                "delivery_time_min": restaurant.delivery_time_min,
                "delivery_time_max": restaurant.delivery_time_max,
                "rating": restaurant.rating,
                "platform_url": restaurant.platform_url,
            })

        # Collect errors
        errors = []
        for platform, pr in result.platform_results.items():
            if not pr.success:
                errors.append({
                    "platform": platform.value,
                    "error": pr.error_message,
                })

        logger.info(
            "Scrape request complete",
            total=result.total_restaurants,
            matched=len(matched),
            unmatched=len(unmatched),
            time_ms=result.search_time_ms,
        )

        return ScrapeResponse(
            success=True,
            total_restaurants=result.total_restaurants,
            platforms_searched=result.platforms_searched,
            platforms_succeeded=result.platforms_succeeded,
            search_time_ms=result.search_time_ms,
            matched_restaurants=matched,
            unmatched_restaurants=unmatched,
            errors=errors,
        )

    except Exception as e:
        logger.error("Scrape request failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/search/single")
async def scrape_single_platform(
    platform: str,
    request: ScrapeRequest,
):
    """
    Scrape a single platform for testing/debugging.

    Useful for testing individual platform scrapers.
    """
    platform_map = {
        "doordash": Platform.DOORDASH,
        "uber_eats": Platform.UBER_EATS,
        "grubhub": Platform.GRUBHUB,
        "seamless": Platform.SEAMLESS,
    }

    if platform.lower() not in platform_map:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown platform: {platform}. Options: {list(platform_map.keys())}"
        )

    try:
        location = Location(
            address=request.address,
            city=request.city,
            state=request.state,
            zip_code=request.zip_code,
        )

        orchestrator = ScraperOrchestrator(
            platforms=[platform_map[platform.lower()]],
            headless=request.headless,
        )

        restaurants = await orchestrator.search_single_platform(
            platform_map[platform.lower()],
            location,
            request.query,
        )

        return {
            "platform": platform,
            "total_restaurants": len(restaurants),
            "restaurants": [
                {
                    "id": r.id,
                    "name": r.name,
                    "delivery_fee": r.delivery_fee,
                    "delivery_time_min": r.delivery_time_min,
                    "delivery_time_max": r.delivery_time_max,
                    "rating": r.rating,
                    "platform_url": r.platform_url,
                    "image_url": r.image_url,
                }
                for r in restaurants
            ],
        }

    except Exception as e:
        logger.error("Single platform scrape failed", error=str(e), platform=platform)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status")
async def scraper_status():
    """Check if the scraper system is ready."""
    try:
        # Try to import playwright
        from playwright.async_api import async_playwright

        return {
            "status": "ready",
            "playwright_installed": True,
            "supported_platforms": ["doordash", "uber_eats", "grubhub", "seamless"],
            "note": "Run 'playwright install firefox' if browsers aren't installed",
        }
    except ImportError:
        return {
            "status": "not_ready",
            "playwright_installed": False,
            "error": "Playwright not installed. Run: pip install playwright && playwright install firefox",
        }
