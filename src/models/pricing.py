"""Pricing and fee models."""

from typing import Optional, List, Dict
from pydantic import BaseModel, Field

from .platform import Platform


class DeliveryFee(BaseModel):
    """Delivery fee information."""

    platform: Platform
    base_fee: float = Field(ge=0.0)
    small_order_fee: Optional[float] = None  # Fee for orders under minimum
    surge_fee: Optional[float] = None  # Peak time additional fee
    distance_fee: Optional[float] = None  # Additional fee based on distance

    # Thresholds
    minimum_order: Optional[float] = None
    free_delivery_minimum: Optional[float] = None

    @property
    def total_fee(self) -> float:
        """Calculate total delivery fee including all components."""
        total = self.base_fee
        if self.surge_fee:
            total += self.surge_fee
        if self.distance_fee:
            total += self.distance_fee
        return total


class ServiceFee(BaseModel):
    """Service/platform fee information."""

    platform: Platform
    fee_type: str = "percentage"  # "percentage" or "flat"
    fee_value: float = Field(ge=0.0)
    min_fee: Optional[float] = None
    max_fee: Optional[float] = None

    def calculate(self, subtotal: float) -> float:
        """Calculate the service fee for a given subtotal."""
        if self.fee_type == "flat":
            return self.fee_value

        # Percentage-based
        fee = subtotal * (self.fee_value / 100)

        if self.min_fee:
            fee = max(fee, self.min_fee)
        if self.max_fee:
            fee = min(fee, self.max_fee)

        return round(fee, 2)


class PriceInfo(BaseModel):
    """Complete price breakdown for an order."""

    platform: Platform
    restaurant_id: str

    # Subtotal
    subtotal: float = Field(ge=0.0)

    # Fees
    delivery_fee: float = Field(ge=0.0, default=0.0)
    service_fee: float = Field(ge=0.0, default=0.0)
    small_order_fee: float = Field(ge=0.0, default=0.0)
    taxes: float = Field(ge=0.0, default=0.0)

    # Discounts
    promo_discount: float = Field(ge=0.0, default=0.0)
    promo_code: Optional[str] = None

    # Tip (suggested)
    suggested_tip: Optional[float] = None

    @property
    def total_fees(self) -> float:
        """Total of all fees."""
        return self.delivery_fee + self.service_fee + self.small_order_fee

    @property
    def total_before_tip(self) -> float:
        """Total including all fees and taxes, before tip."""
        return self.subtotal + self.total_fees + self.taxes - self.promo_discount

    @property
    def total_with_tip(self) -> float:
        """Total including suggested tip."""
        tip = self.suggested_tip or 0.0
        return self.total_before_tip + tip


class PriceComparison(BaseModel):
    """Price comparison across platforms for the same order."""

    restaurant_name: str
    item_names: List[str] = []
    subtotal: float  # Assumed same menu prices for comparison

    # Price info from each platform
    platforms: Dict[Platform, PriceInfo] = {}

    # Analysis
    cheapest_platform: Optional[Platform] = None
    most_expensive_platform: Optional[Platform] = None
    max_savings: float = 0.0

    def analyze(self) -> None:
        """Analyze prices and set comparison fields."""
        if not self.platforms:
            return

        totals = {
            platform: info.total_before_tip
            for platform, info in self.platforms.items()
        }

        self.cheapest_platform = min(totals, key=totals.get)
        self.most_expensive_platform = max(totals, key=totals.get)
        self.max_savings = totals[self.most_expensive_platform] - totals[self.cheapest_platform]

    def get_savings_vs_platform(self, from_platform: Platform, to_platform: Platform) -> float:
        """Calculate savings switching from one platform to another."""
        if from_platform not in self.platforms or to_platform not in self.platforms:
            return 0.0

        from_total = self.platforms[from_platform].total_before_tip
        to_total = self.platforms[to_platform].total_before_tip

        return from_total - to_total


class PlatformPricingRules(BaseModel):
    """Pricing rules and typical fees for a platform."""

    platform: Platform

    # Delivery fees
    typical_delivery_fee_min: float = 0.0
    typical_delivery_fee_max: float = 5.99
    free_delivery_threshold: Optional[float] = None

    # Service fees
    service_fee_percentage: float = 15.0  # Typical percentage
    service_fee_min: Optional[float] = None
    service_fee_max: Optional[float] = None

    # Small order
    small_order_threshold: Optional[float] = 10.0
    small_order_fee: Optional[float] = 2.0

    # Subscription benefits (e.g., DashPass, Uber One)
    subscription_name: Optional[str] = None
    subscription_free_delivery_threshold: Optional[float] = None
    subscription_service_fee_discount: Optional[float] = None
