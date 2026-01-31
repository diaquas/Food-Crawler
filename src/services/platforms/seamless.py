"""Seamless platform service implementation.

Note: Seamless is owned by Grubhub and shares much of the same infrastructure.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime

from src.models import (
    Platform,
    PlatformConfig,
    Restaurant,
    Menu,
    MenuCategory,
    MenuItem,
    Location,
    PriceInfo,
    DeliveryFee,
)
from src.services.base import BasePlatformService
from .grubhub import GrubHubService


class SeamlessService(GrubHubService):
    """Service for interacting with Seamless.

    Seamless is part of Grubhub's parent company, so it shares
    much of the same backend infrastructure. This class extends
    GrubHubService and overrides platform-specific details.
    """

    platform = Platform.SEAMLESS

    API_BASE = "https://www.seamless.com"
    # Seamless uses Grubhub's API infrastructure
    API_ENDPOINT = "https://api-gtm.grubhub.com"

    def _get_default_headers(self) -> Dict[str, str]:
        """Get Seamless-specific headers."""
        headers = super()._get_default_headers()
        headers.update({
            "Origin": "https://www.seamless.com",
            "Referer": "https://www.seamless.com/",
        })
        return headers

    def _parse_restaurant(self, data: Dict[str, Any], location: Optional[Location] = None) -> Restaurant:
        """Parse a Seamless restaurant."""
        # Use parent parsing and override platform
        restaurant = super()._parse_restaurant(data, location)

        # Override platform-specific fields
        restaurant.platform = Platform.SEAMLESS
        restaurant.platform_url = f"{self.API_BASE}/restaurant/{data.get('slug', data.get('restaurant_id', ''))}"

        return restaurant

    async def get_delivery_fee(
        self,
        restaurant_id: str,
        location: Location,
        subtotal: Optional[float] = None,
    ) -> Optional[DeliveryFee]:
        """Get delivery fee for a Seamless order."""
        # Seamless often has corporate account benefits
        base_fee = 0.00 if (subtotal or 0) >= 20 else 1.99

        return DeliveryFee(
            platform=Platform.SEAMLESS,
            base_fee=base_fee,
            small_order_fee=1.00 if (subtotal or 0) < 10 else None,
            minimum_order=10.0,
            free_delivery_minimum=20.0,
        )

    async def calculate_order_total(
        self,
        restaurant_id: str,
        items: List[Dict[str, Any]],
        location: Location,
    ) -> Optional[PriceInfo]:
        """Calculate the total for a Seamless order."""
        subtotal = sum(
            item.get("price", 0) * item.get("quantity", 1)
            for item in items
        )

        delivery_fee_info = await self.get_delivery_fee(restaurant_id, location, subtotal)
        delivery_fee = delivery_fee_info.total_fee if delivery_fee_info else 1.99

        # Seamless service fee (typically lower, around 6-8%)
        service_fee = round(subtotal * 0.06, 2)

        # Small order fee
        small_order_fee = 1.00 if subtotal < 10 else 0

        # Estimated taxes
        taxes = round((subtotal + service_fee) * 0.08875, 2)

        return PriceInfo(
            platform=Platform.SEAMLESS,
            restaurant_id=restaurant_id,
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            service_fee=service_fee,
            small_order_fee=small_order_fee,
            taxes=taxes,
            suggested_tip=round(subtotal * 0.18, 2),
        )

    def _get_mock_restaurants(self, location: Location, query: Optional[str]) -> List[Restaurant]:
        """Return mock restaurant data for demonstration."""
        mock_restaurants = [
            Restaurant(
                id="sl_12345",
                platform=Platform.SEAMLESS,
                platform_url="https://www.seamless.com/restaurant/joes-pizza",
                name="Joe's Pizza",
                description="Classic New York pizza joint",
                cuisine_types=["Pizza", "Italian"],
                address="123 Main St",
                city=location.city,
                state=location.state,
                zip_code=location.zip_code,
                rating=4.5,
                review_count=2250,
                delivery_time_min=20,
                delivery_time_max=35,
                delivery_fee=0.00,
                has_free_delivery=True,
                minimum_order=10.0,
                is_open=True,
                promotions=["Free delivery on orders $20+"],
            ),
            Restaurant(
                id="sl_23456",
                platform=Platform.SEAMLESS,
                platform_url="https://www.seamless.com/restaurant/burger-palace",
                name="Burger Palace",
                description="Premium burgers and sides",
                cuisine_types=["Burgers", "American"],
                address="456 Oak Ave",
                city=location.city,
                state=location.state,
                zip_code=location.zip_code,
                rating=4.3,
                review_count=1100,
                delivery_time_min=25,
                delivery_time_max=40,
                delivery_fee=1.99,
                minimum_order=12.0,
                is_open=True,
            ),
            Restaurant(
                id="sl_34567",
                platform=Platform.SEAMLESS,
                platform_url="https://www.seamless.com/restaurant/pho-house",
                name="Pho House",
                description="Vietnamese pho and banh mi",
                cuisine_types=["Vietnamese", "Asian", "Soup"],
                address="789 Elm St",
                city=location.city,
                state=location.state,
                zip_code=location.zip_code,
                rating=4.7,
                review_count=430,
                delivery_time_min=25,
                delivery_time_max=40,
                delivery_fee=0.00,
                has_free_delivery=True,
                minimum_order=15.0,
                is_open=True,
            ),
        ]

        if query:
            query_lower = query.lower()
            return [r for r in mock_restaurants if query_lower in r.name.lower()]

        return mock_restaurants

    def _get_mock_menu(self, restaurant_id: str) -> Menu:
        """Return mock menu data."""
        return Menu(
            restaurant_id=restaurant_id,
            platform=Platform.SEAMLESS,
            categories=[
                MenuCategory(
                    name="Popular",
                    items=[
                        MenuItem(
                            id="sl_item_1",
                            platform=Platform.SEAMLESS,
                            restaurant_id=restaurant_id,
                            name="Classic Burger",
                            description="Juicy beef burger with fresh toppings",
                            base_price=12.49,
                            is_popular=True,
                        ),
                        MenuItem(
                            id="sl_item_2",
                            platform=Platform.SEAMLESS,
                            restaurant_id=restaurant_id,
                            name="Cheese Fries",
                            description="Crispy fries with melted cheese",
                            base_price=6.49,
                            is_popular=True,
                        ),
                    ],
                ),
            ],
        )
