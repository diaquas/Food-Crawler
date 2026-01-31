"""API routes for the Food Delivery Comparison App."""

from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, Field
import structlog

from src.models import (
    Platform,
    Location,
    SearchQuery,
    SearchResult,
    RestaurantMatch,
    RestaurantComparison,
    ComparisonResult,
)
from src.services import RestaurantAggregator, ComparisonEngine

logger = structlog.get_logger()

router = APIRouter(tags=["restaurants"])


# Request/Response Models
class SearchRequest(BaseModel):
    """Request body for restaurant search."""

    address: str = Field(..., description="Delivery address")
    city: Optional[str] = Field(None, description="City name")
    state: Optional[str] = Field(None, description="State abbreviation")
    zip_code: Optional[str] = Field(None, description="ZIP code")
    latitude: Optional[float] = Field(None, description="Latitude for precise location")
    longitude: Optional[float] = Field(None, description="Longitude for precise location")

    query: Optional[str] = Field(None, description="Search query (restaurant name, cuisine)")
    cuisine_types: List[str] = Field(default=[], description="Filter by cuisine types")

    platforms: List[Platform] = Field(
        default=[],
        description="Platforms to search. Empty = all platforms"
    )

    max_delivery_fee: Optional[float] = Field(None, description="Maximum delivery fee")
    max_delivery_time: Optional[int] = Field(None, description="Maximum delivery time in minutes")
    min_rating: Optional[float] = Field(None, ge=0, le=5, description="Minimum rating")
    free_delivery_only: bool = Field(False, description="Only show free delivery options")
    open_now: bool = Field(False, description="Only show currently open restaurants")

    sort_by: str = Field(
        "best_match",
        description="Sort by: best_match, price, delivery_time, rating"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "address": "123 Main St",
                "city": "New York",
                "state": "NY",
                "zip_code": "10001",
                "query": "pizza",
                "max_delivery_fee": 5.0,
                "sort_by": "price",
            }
        }


class SearchResponse(BaseModel):
    """Response for restaurant search."""

    total_results: int
    platforms_searched: int
    platforms_succeeded: int
    search_time_ms: float
    matched_restaurants: List[dict]  # Simplified for response
    unmatched_restaurants: List[dict]

    class Config:
        json_schema_extra = {
            "example": {
                "total_results": 15,
                "platforms_searched": 4,
                "platforms_succeeded": 4,
                "search_time_ms": 1250.5,
                "matched_restaurants": [
                    {
                        "name": "Joe's Pizza",
                        "platforms": ["doordash", "uber_eats", "grubhub"],
                        "best_price_platform": "grubhub",
                        "lowest_delivery_fee": 0.99,
                        "fastest_delivery": "20-30 min",
                        "highest_rating": 4.6,
                    }
                ],
                "unmatched_restaurants": [],
            }
        }


class CompareRequest(BaseModel):
    """Request for comparing a specific restaurant."""

    restaurant_name: str = Field(..., description="Restaurant name to compare")
    address: str = Field(..., description="Delivery address")
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None


class PlatformInfo(BaseModel):
    """Information about a single platform for a restaurant."""

    platform: str
    platform_display_name: str
    restaurant_id: str
    delivery_fee: Optional[float]
    delivery_time: Optional[str]
    rating: Optional[float]
    review_count: Optional[int]
    promotions: List[str] = []
    platform_url: Optional[str]


class CompareResponse(BaseModel):
    """Response for restaurant comparison."""

    restaurant_name: str
    found_on_platforms: int
    platforms: List[PlatformInfo]
    recommendation: Optional[dict]
    potential_savings: float


class OrderCompareRequest(BaseModel):
    """Request for comparing order prices."""

    restaurant_name: str
    address: str
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None
    items: List[dict] = Field(..., description="Items to order with quantities")


class OrderCompareResponse(BaseModel):
    """Response for order price comparison."""

    restaurant_name: str
    platforms: List[dict]
    best_price: dict
    max_savings: float
    savings_percentage: float


# Dependency for aggregator
async def get_aggregator() -> RestaurantAggregator:
    """Get a configured RestaurantAggregator instance."""
    return RestaurantAggregator()


# Routes
@router.post("/search", response_model=SearchResponse)
async def search_restaurants(
    request: SearchRequest,
    aggregator: RestaurantAggregator = Depends(get_aggregator),
):
    """
    Search for restaurants across all delivery platforms.

    This endpoint searches DoorDash, Uber Eats, Grubhub, and Seamless
    simultaneously and returns matched restaurants with comparison data.
    """
    try:
        # Build search query
        query = SearchQuery(
            address=request.address,
            city=request.city,
            state=request.state,
            zip_code=request.zip_code,
            latitude=request.latitude,
            longitude=request.longitude,
            query=request.query,
            cuisine_types=request.cuisine_types,
            platforms=request.platforms,
            max_delivery_fee=request.max_delivery_fee,
            max_delivery_time=request.max_delivery_time,
            min_rating=request.min_rating,
            free_delivery_only=request.free_delivery_only,
            open_now=request.open_now,
            sort_by=request.sort_by,
        )

        # Execute search
        result = await aggregator.search(query)

        # Format matched restaurants
        matched = []
        for match in result.matched_restaurants:
            matched.append(_format_restaurant_match(match))

        # Format unmatched restaurants
        unmatched = []
        for restaurant in result.unmatched_restaurants:
            unmatched.append({
                "name": restaurant.name,
                "platform": restaurant.platform.value,
                "delivery_fee": restaurant.delivery_fee,
                "delivery_time": restaurant.delivery_time_display,
                "rating": restaurant.rating,
            })

        return SearchResponse(
            total_results=result.total_restaurants,
            platforms_searched=result.platforms_searched,
            platforms_succeeded=result.platforms_succeeded,
            search_time_ms=result.search_time_ms,
            matched_restaurants=matched,
            unmatched_restaurants=unmatched,
        )

    except Exception as e:
        logger.error("Search failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        await aggregator.close()


@router.post("/compare", response_model=CompareResponse)
async def compare_restaurant(
    request: CompareRequest,
    aggregator: RestaurantAggregator = Depends(get_aggregator),
):
    """
    Compare a specific restaurant across all platforms.

    Returns detailed comparison including prices, delivery times,
    ratings, and a recommendation for the best platform to order from.
    """
    try:
        location = Location(
            address=request.address,
            city=request.city or "",
            state=request.state or "",
            zip_code=request.zip_code or "",
        )

        # Find the restaurant across platforms
        match = await aggregator.get_restaurant_comparison(
            request.restaurant_name,
            location,
        )

        if not match:
            raise HTTPException(
                status_code=404,
                detail=f"Restaurant '{request.restaurant_name}' not found on any platform"
            )

        # Build comparison
        comparison_engine = ComparisonEngine()
        comparison = comparison_engine.compare_restaurant(match)

        # Format platforms
        platforms = []
        for platform, restaurant in match.platforms.items():
            platforms.append(PlatformInfo(
                platform=platform.value,
                platform_display_name=platform.display_name,
                restaurant_id=restaurant.id,
                delivery_fee=restaurant.delivery_fee,
                delivery_time=restaurant.delivery_time_display,
                rating=restaurant.rating,
                review_count=restaurant.review_count,
                promotions=restaurant.promotions,
                platform_url=restaurant.platform_url,
            ))

        # Build recommendation
        recommendation = None
        if comparison.recommended_platform:
            recommendation = {
                "platform": comparison.recommended_platform.value,
                "platform_display_name": comparison.recommended_platform.display_name,
                "reason": comparison.recommendation_reason,
            }

        return CompareResponse(
            restaurant_name=match.canonical_name,
            found_on_platforms=match.platform_count,
            platforms=platforms,
            recommendation=recommendation,
            potential_savings=comparison.potential_savings,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Comparison failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        await aggregator.close()


@router.post("/compare-order", response_model=OrderCompareResponse)
async def compare_order_prices(
    request: OrderCompareRequest,
    aggregator: RestaurantAggregator = Depends(get_aggregator),
):
    """
    Compare prices for a specific order across platforms.

    Provide items with prices and quantities to get a full price
    breakdown including delivery fees, service fees, and taxes.
    """
    try:
        location = Location(
            address=request.address,
            city=request.city or "",
            state=request.state or "",
            zip_code=request.zip_code or "",
        )

        # Find the restaurant
        match = await aggregator.get_restaurant_comparison(
            request.restaurant_name,
            location,
        )

        if not match:
            raise HTTPException(
                status_code=404,
                detail=f"Restaurant '{request.restaurant_name}' not found"
            )

        # Calculate prices for each platform
        from src.services.base import BasePlatformService
        from src.models import PriceInfo

        prices_by_platform = {}

        for platform, restaurant in match.platforms.items():
            service = aggregator._get_service(platform)
            async with service:
                price_info = await service.calculate_order_total(
                    restaurant.id,
                    request.items,
                    location,
                )
                if price_info:
                    prices_by_platform[platform] = price_info

        if not prices_by_platform:
            raise HTTPException(
                status_code=500,
                detail="Could not calculate prices for any platform"
            )

        # Compare
        comparison_engine = ComparisonEngine()
        result = comparison_engine.compare_order(
            match,
            request.items,
            prices_by_platform,
        )

        # Format response
        platforms = []
        for platform, price_info in prices_by_platform.items():
            restaurant = match.platforms.get(platform)
            platforms.append({
                "platform": platform.value,
                "platform_display_name": platform.display_name,
                "subtotal": price_info.subtotal,
                "delivery_fee": price_info.delivery_fee,
                "service_fee": price_info.service_fee,
                "taxes": price_info.taxes,
                "total": price_info.total_before_tip,
                "delivery_time": restaurant.delivery_time_display if restaurant else None,
            })

        # Sort by total
        platforms.sort(key=lambda x: x["total"])

        best_price = {
            "platform": result.best_price[0].value if result.best_price else None,
            "platform_display_name": result.best_price[0].display_name if result.best_price else None,
            "total": result.best_price[1].total_before_tip if result.best_price else None,
        }

        return OrderCompareResponse(
            restaurant_name=match.canonical_name,
            platforms=platforms,
            best_price=best_price,
            max_savings=result.max_savings_amount,
            savings_percentage=result.max_savings_percentage,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Order comparison failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        await aggregator.close()


@router.get("/platforms")
async def list_platforms():
    """List all supported delivery platforms."""
    return {
        "platforms": [
            {
                "id": platform.value,
                "name": platform.display_name,
                "base_url": platform.base_url,
            }
            for platform in Platform
        ]
    }


@router.get("/cuisines")
async def list_cuisines():
    """List common cuisine types for filtering."""
    cuisines = [
        "American",
        "Chinese",
        "Mexican",
        "Italian",
        "Japanese",
        "Indian",
        "Thai",
        "Pizza",
        "Burgers",
        "Sushi",
        "Healthy",
        "Fast Food",
        "Breakfast",
        "Dessert",
        "Vietnamese",
        "Korean",
        "Mediterranean",
        "Greek",
        "Caribbean",
        "Soul Food",
    ]
    return {"cuisines": cuisines}


def _format_restaurant_match(match: RestaurantMatch) -> dict:
    """Format a RestaurantMatch for API response."""
    # Get best values across platforms
    lowest_fee = float('inf')
    fastest_time = float('inf')
    highest_rating = 0.0

    for restaurant in match.platforms.values():
        if restaurant.delivery_fee is not None:
            lowest_fee = min(lowest_fee, restaurant.delivery_fee)
        if restaurant.delivery_time_max is not None:
            fastest_time = min(fastest_time, restaurant.delivery_time_max)
        if restaurant.rating is not None:
            highest_rating = max(highest_rating, restaurant.rating)

    # Get fastest delivery display
    fastest_restaurant = None
    for restaurant in match.platforms.values():
        if restaurant.delivery_time_max == fastest_time:
            fastest_restaurant = restaurant
            break

    return {
        "name": match.canonical_name,
        "address": match.canonical_address,
        "cuisine_types": match.cuisine_types,
        "platforms": [p.value for p in match.available_platforms],
        "platform_count": match.platform_count,
        "match_confidence": match.match_confidence,
        "best_price_platform": match.best_price_platform.value if match.best_price_platform else None,
        "lowest_delivery_fee": lowest_fee if lowest_fee != float('inf') else None,
        "fastest_delivery": fastest_restaurant.delivery_time_display if fastest_restaurant else None,
        "highest_rating": highest_rating if highest_rating > 0 else None,
        "best_rating_platform": match.best_rating_platform.value if match.best_rating_platform else None,
    }
