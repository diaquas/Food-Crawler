"""Search and comparison result models."""

from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field

from .platform import Platform
from .restaurant import Restaurant, RestaurantMatch
from .menu import MenuItem, MenuItemMatch
from .pricing import PriceComparison, PriceInfo
from .location import Location


class SearchQuery(BaseModel):
    """Search query parameters."""

    # Location (required)
    address: str
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    # Search terms
    query: Optional[str] = None
    cuisine_types: List[str] = []

    # Filters
    platforms: List[Platform] = []  # Empty = all platforms
    max_delivery_fee: Optional[float] = None
    max_delivery_time: Optional[int] = None
    min_rating: Optional[float] = Field(default=None, ge=0.0, le=5.0)
    free_delivery_only: bool = False
    open_now: bool = False

    # Sorting
    sort_by: str = "best_match"  # best_match, price, delivery_time, rating

    # Pagination
    limit: int = Field(default=50, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class PlatformSearchResult(BaseModel):
    """Search results from a single platform."""

    platform: Platform
    restaurants: List[Restaurant] = []
    total_count: int = 0
    search_time_ms: float = 0.0
    success: bool = True
    error_message: Optional[str] = None


class SearchResult(BaseModel):
    """Combined search results across all platforms."""

    query: SearchQuery

    # Results per platform
    platform_results: Dict[Platform, PlatformSearchResult] = {}

    # Matched restaurants (same restaurant on multiple platforms)
    matched_restaurants: List[RestaurantMatch] = []

    # Unmatched restaurants (only on one platform)
    unmatched_restaurants: List[Restaurant] = []

    # Metadata
    total_restaurants: int = 0
    platforms_searched: int = 0
    platforms_succeeded: int = 0
    search_time_ms: float = 0.0
    searched_at: datetime = Field(default_factory=datetime.utcnow)

    @property
    def has_matches(self) -> bool:
        """Check if there are any matched restaurants."""
        return len(self.matched_restaurants) > 0


class RestaurantComparison(BaseModel):
    """Detailed comparison for a single restaurant across platforms."""

    match: RestaurantMatch

    # Fee comparison
    delivery_fees: Dict[Platform, float] = {}
    service_fees: Dict[Platform, float] = {}
    minimum_orders: Dict[Platform, float] = {}

    # Time comparison
    delivery_times: Dict[Platform, tuple[int, int]] = {}  # (min, max) in minutes

    # Rating comparison
    ratings: Dict[Platform, float] = {}
    review_counts: Dict[Platform, int] = {}

    # Promotions
    promotions: Dict[Platform, List[str]] = {}

    # Recommendation
    recommended_platform: Optional[Platform] = None
    recommendation_reason: Optional[str] = None
    potential_savings: float = 0.0


class ComparisonResult(BaseModel):
    """Complete comparison result for a specific order."""

    restaurant_name: str
    restaurant_match: RestaurantMatch

    # Items being compared
    items: List[MenuItemMatch] = []

    # Price breakdown by platform
    price_comparison: PriceComparison

    # Best options
    best_price: Optional[tuple[Platform, PriceInfo]] = None
    best_delivery_time: Optional[tuple[Platform, int]] = None
    best_overall: Optional[Platform] = None

    # Savings analysis
    max_savings_amount: float = 0.0
    max_savings_percentage: float = 0.0

    # Generated at
    generated_at: datetime = Field(default_factory=datetime.utcnow)

    def to_summary(self) -> Dict[str, Any]:
        """Generate a summary of the comparison."""
        return {
            "restaurant": self.restaurant_name,
            "available_on": [p.value for p in self.restaurant_match.available_platforms],
            "best_price_platform": self.best_price[0].value if self.best_price else None,
            "best_price_total": self.best_price[1].total_before_tip if self.best_price else None,
            "max_savings": self.max_savings_amount,
            "savings_percentage": self.max_savings_percentage,
        }


class TrendingRestaurant(BaseModel):
    """A trending or popular restaurant."""

    restaurant: RestaurantMatch
    trend_score: float = 0.0
    order_count_24h: Optional[int] = None
    is_new: bool = False
    is_promoted: bool = False


class RecommendationResult(BaseModel):
    """Personalized recommendations."""

    location: Location
    trending: List[TrendingRestaurant] = []
    best_deals: List[RestaurantMatch] = []
    fastest_delivery: List[RestaurantMatch] = []
    highest_rated: List[RestaurantMatch] = []

    generated_at: datetime = Field(default_factory=datetime.utcnow)
