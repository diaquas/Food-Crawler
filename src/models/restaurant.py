"""Restaurant models."""

from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, HttpUrl

from .platform import Platform
from .location import Location


class RestaurantHours(BaseModel):
    """Operating hours for a restaurant."""

    day: str  # e.g., "monday", "tuesday"
    open_time: str  # e.g., "09:00"
    close_time: str  # e.g., "22:00"
    is_closed: bool = False


class Restaurant(BaseModel):
    """Restaurant information from a single platform."""

    # Identifiers
    id: str  # Platform-specific ID
    platform: Platform
    platform_url: Optional[str] = None

    # Basic info
    name: str
    description: Optional[str] = None
    cuisine_types: List[str] = []

    # Location
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    # Ratings and reviews
    rating: Optional[float] = Field(default=None, ge=0.0, le=5.0)
    review_count: Optional[int] = Field(default=None, ge=0)

    # Delivery info
    delivery_time_min: Optional[int] = None  # minutes
    delivery_time_max: Optional[int] = None  # minutes
    delivery_fee: Optional[float] = None
    minimum_order: Optional[float] = None

    # Status
    is_open: bool = True
    accepts_orders: bool = True

    # Operating hours
    hours: List[RestaurantHours] = []

    # Images
    image_url: Optional[str] = None
    logo_url: Optional[str] = None

    # Promotions
    promotions: List[str] = []
    has_free_delivery: bool = False

    # Metadata
    fetched_at: datetime = Field(default_factory=datetime.utcnow)
    raw_data: Optional[Dict[str, Any]] = None

    @property
    def delivery_time_display(self) -> str:
        """Human-readable delivery time."""
        if self.delivery_time_min and self.delivery_time_max:
            return f"{self.delivery_time_min}-{self.delivery_time_max} min"
        elif self.delivery_time_min:
            return f"{self.delivery_time_min}+ min"
        return "Unknown"

    @property
    def full_address(self) -> Optional[str]:
        """Full formatted address."""
        parts = [self.address, self.city, self.state, self.zip_code]
        valid_parts = [p for p in parts if p]
        return ", ".join(valid_parts) if valid_parts else None


class RestaurantMatch(BaseModel):
    """A restaurant matched across multiple platforms."""

    # Canonical info (merged from all platforms)
    canonical_name: str
    canonical_address: Optional[str] = None
    cuisine_types: List[str] = []

    # Matching confidence
    match_confidence: float = Field(ge=0.0, le=1.0)

    # Restaurant data from each platform
    platforms: Dict[Platform, Restaurant] = {}

    # Best options
    best_price_platform: Optional[Platform] = None
    best_delivery_time_platform: Optional[Platform] = None
    best_rating_platform: Optional[Platform] = None

    @property
    def available_platforms(self) -> List[Platform]:
        """List of platforms where this restaurant is available."""
        return list(self.platforms.keys())

    @property
    def platform_count(self) -> int:
        """Number of platforms this restaurant is on."""
        return len(self.platforms)

    def get_best_overall(self) -> Optional[tuple[Platform, Restaurant]]:
        """Get the best overall option considering price, time, and rating."""
        if not self.platforms:
            return None

        def score(platform: Platform, restaurant: Restaurant) -> float:
            """Calculate a composite score (lower is better)."""
            score = 0.0

            # Delivery fee (weight: 40%)
            if restaurant.delivery_fee is not None:
                score += restaurant.delivery_fee * 0.4

            # Delivery time (weight: 30%)
            if restaurant.delivery_time_max is not None:
                score += restaurant.delivery_time_max * 0.3

            # Rating inverted (weight: 30%)
            if restaurant.rating is not None:
                score -= restaurant.rating * 6  # Invert so higher rating = lower score

            return score

        best = min(
            self.platforms.items(),
            key=lambda x: score(x[0], x[1])
        )
        return best


class RestaurantSearchParams(BaseModel):
    """Parameters for searching restaurants."""

    query: Optional[str] = None
    cuisine_types: List[str] = []
    max_delivery_fee: Optional[float] = None
    max_delivery_time: Optional[int] = None
    min_rating: Optional[float] = Field(default=None, ge=0.0, le=5.0)
    is_open_now: bool = False
    free_delivery_only: bool = False
    sort_by: str = "relevance"  # relevance, rating, delivery_time, delivery_fee
