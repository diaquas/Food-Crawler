"""Uber Eats platform service implementation."""

from typing import Optional, List, Dict, Any
from datetime import datetime
import re

from src.models import (
    Platform,
    PlatformConfig,
    Restaurant,
    Menu,
    MenuCategory,
    MenuItem,
    MenuItemOptionGroup,
    MenuItemOption,
    Location,
    PriceInfo,
    DeliveryFee,
)
from src.services.base import BasePlatformService


class UberEatsService(BasePlatformService):
    """Service for interacting with Uber Eats."""

    platform = Platform.UBER_EATS

    API_BASE = "https://www.ubereats.com"
    API_ENDPOINT = "https://www.ubereats.com/api"

    def _get_default_headers(self) -> Dict[str, str]:
        """Get Uber Eats-specific headers."""
        headers = super()._get_default_headers()
        headers.update({
            "Content-Type": "application/json",
            "Origin": "https://www.ubereats.com",
            "Referer": "https://www.ubereats.com/",
            "X-CSRF-Token": "x",  # Would be dynamically fetched
        })
        return headers

    async def search_restaurants(
        self,
        location: Location,
        query: Optional[str] = None,
        cuisine_types: Optional[List[str]] = None,
        **kwargs,
    ) -> List[Restaurant]:
        """Search for restaurants on Uber Eats."""
        request_payload = {
            "userQuery": query or "",
            "date": "",
            "startTime": 0,
            "endTime": 0,
            "carouselId": "",
            "sortAndFilters": [],
            "marketingFeedType": "",
            "billboardUuid": "",
            "promotionUuid": "",
            "targetingStoreTag": "",
            "venueId": "",
        }

        try:
            response = await self._make_request(
                "POST",
                f"{self.API_ENDPOINT}/getSearchFeed",
                json=request_payload,
            )
            data = response.json()
            return self._parse_search_results(data, location)
        except Exception as e:
            self._logger.error("Uber Eats search failed", error=str(e))
            return self._get_mock_restaurants(location, query)

    def _parse_search_results(self, data: Dict[str, Any], location: Location) -> List[Restaurant]:
        """Parse Uber Eats search results."""
        restaurants = []
        feed_items = data.get("data", {}).get("feedItems", [])

        for item in feed_items:
            if item.get("type") == "STORE":
                try:
                    store_data = item.get("store", {})
                    restaurant = self._parse_restaurant(store_data, location)
                    restaurants.append(restaurant)
                except Exception as e:
                    self._logger.warning("Failed to parse restaurant", error=str(e))

        return restaurants

    def _parse_restaurant(self, data: Dict[str, Any], location: Optional[Location] = None) -> Restaurant:
        """Parse an Uber Eats store into a Restaurant."""
        # Parse delivery time
        eta = data.get("etaRange", {})
        time_min = eta.get("min")
        time_max = eta.get("max")

        # Parse delivery fee
        delivery_fee = None
        fee_info = data.get("deliveryFee", {})
        if isinstance(fee_info, dict):
            delivery_fee = fee_info.get("value", 0) / 100
        elif isinstance(fee_info, (int, float)):
            delivery_fee = fee_info / 100

        # Get rating
        rating = None
        rating_info = data.get("rating", {})
        if isinstance(rating_info, dict):
            rating = rating_info.get("ratingValue")
        elif isinstance(rating_info, (int, float)):
            rating = rating_info

        return Restaurant(
            id=str(data.get("uuid", data.get("id", ""))),
            platform=Platform.UBER_EATS,
            platform_url=f"{self.API_BASE}/store/{data.get('slug', data.get('uuid', ''))}",
            name=data.get("title", data.get("name", "Unknown")),
            description=data.get("heroImageDescription"),
            cuisine_types=data.get("categories", []),
            address=location.address if location else None,
            city=location.city if location else None,
            state=location.state if location else None,
            zip_code=location.zip_code if location else None,
            rating=rating,
            review_count=data.get("rating", {}).get("reviewCount") if isinstance(data.get("rating"), dict) else None,
            delivery_time_min=time_min,
            delivery_time_max=time_max,
            delivery_fee=delivery_fee,
            minimum_order=data.get("minimumDeliveryThreshold"),
            is_open=data.get("isOpen", True),
            accepts_orders=not data.get("isUnavailable", False),
            image_url=data.get("heroImageUrl"),
            has_free_delivery=data.get("hasFreeDelivery", False),
            raw_data=data,
        )

    async def get_restaurant_details(self, restaurant_id: str) -> Optional[Restaurant]:
        """Get detailed restaurant information from Uber Eats."""
        try:
            response = await self._make_request(
                "POST",
                f"{self.API_ENDPOINT}/getStoreV1",
                json={"storeUuid": restaurant_id},
            )
            data = response.json()
            store = data.get("data", {})
            if store:
                return self._parse_restaurant(store)
        except Exception as e:
            self._logger.error("Failed to get restaurant details", error=str(e))

        return None

    async def get_menu(self, restaurant_id: str) -> Optional[Menu]:
        """Get the menu for an Uber Eats restaurant."""
        try:
            response = await self._make_request(
                "POST",
                f"{self.API_ENDPOINT}/getStoreV1",
                json={"storeUuid": restaurant_id},
            )
            data = response.json()
            menu_data = data.get("data", {}).get("menu", {})
            return self._parse_menu(restaurant_id, menu_data)
        except Exception as e:
            self._logger.error("Failed to get menu", error=str(e))
            return self._get_mock_menu(restaurant_id)

    def _parse_menu(self, restaurant_id: str, data: Dict[str, Any]) -> Menu:
        """Parse Uber Eats menu data."""
        categories = []

        for section in data.get("sections", []):
            items = []
            for item_uuid in section.get("itemUuids", []):
                item_data = data.get("items", {}).get(item_uuid)
                if item_data:
                    item = self._parse_menu_item(restaurant_id, item_data)
                    items.append(item)

            if items:
                category = MenuCategory(
                    name=section.get("title", "Menu"),
                    items=items,
                )
                categories.append(category)

        return Menu(
            restaurant_id=restaurant_id,
            platform=Platform.UBER_EATS,
            categories=categories,
        )

    def _parse_menu_item(self, restaurant_id: str, data: Dict[str, Any]) -> MenuItem:
        """Parse an Uber Eats menu item."""
        # Parse price
        price = data.get("price", 0)
        if isinstance(price, dict):
            price = price.get("value", 0)
        base_price = price / 100 if price > 100 else price

        # Parse discounted price
        discounted_price = None
        if data.get("discountedPrice"):
            dp = data.get("discountedPrice")
            if isinstance(dp, dict):
                discounted_price = dp.get("value", 0) / 100
            else:
                discounted_price = dp / 100 if dp > 100 else dp

        return MenuItem(
            id=str(data.get("uuid", data.get("id", ""))),
            platform=Platform.UBER_EATS,
            restaurant_id=restaurant_id,
            name=data.get("title", data.get("name", "Unknown")),
            description=data.get("description"),
            base_price=base_price,
            discounted_price=discounted_price,
            is_available=data.get("isAvailable", True),
            is_popular=data.get("isPopular", False),
            image_url=data.get("imageUrl"),
        )

    async def get_delivery_fee(
        self,
        restaurant_id: str,
        location: Location,
        subtotal: Optional[float] = None,
    ) -> Optional[DeliveryFee]:
        """Get delivery fee for an Uber Eats order."""
        # Uber Eats typically has variable fees
        base_fee = 2.49 if (subtotal or 0) >= 15 else 3.99

        return DeliveryFee(
            platform=Platform.UBER_EATS,
            base_fee=base_fee,
            small_order_fee=2.00 if (subtotal or 0) < 10 else None,
            minimum_order=10.0,
            free_delivery_minimum=None,  # Usually requires Uber One
        )

    async def calculate_order_total(
        self,
        restaurant_id: str,
        items: List[Dict[str, Any]],
        location: Location,
    ) -> Optional[PriceInfo]:
        """Calculate the total for an Uber Eats order."""
        subtotal = sum(
            item.get("price", 0) * item.get("quantity", 1)
            for item in items
        )

        delivery_fee_info = await self.get_delivery_fee(restaurant_id, location, subtotal)
        delivery_fee = delivery_fee_info.total_fee if delivery_fee_info else 3.99

        # Uber Eats service fee (typically 15%)
        service_fee = round(subtotal * 0.15, 2)
        service_fee = min(service_fee, 9.99)  # Often capped

        # Small order fee
        small_order_fee = 2.00 if subtotal < 10 else 0

        # Estimated taxes
        taxes = round((subtotal + service_fee) * 0.08875, 2)

        return PriceInfo(
            platform=Platform.UBER_EATS,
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
                id="ue_12345",
                platform=Platform.UBER_EATS,
                platform_url="https://www.ubereats.com/store/joes-pizza",
                name="Joe's Pizza",
                description="Best NY pizza since 1975",
                cuisine_types=["Pizza", "Italian"],
                address="123 Main St",
                city=location.city,
                state=location.state,
                zip_code=location.zip_code,
                rating=4.6,
                review_count=2100,
                delivery_time_min=20,
                delivery_time_max=30,
                delivery_fee=2.49,
                minimum_order=10.0,
                is_open=True,
            ),
            Restaurant(
                id="ue_23456",
                platform=Platform.UBER_EATS,
                platform_url="https://www.ubereats.com/store/burger-palace",
                name="Burger Palace",
                description="Gourmet burgers made fresh",
                cuisine_types=["Burgers", "American"],
                address="456 Oak Ave",
                city=location.city,
                state=location.state,
                zip_code=location.zip_code,
                rating=4.4,
                review_count=1560,
                delivery_time_min=25,
                delivery_time_max=40,
                delivery_fee=3.99,
                minimum_order=15.0,
                is_open=True,
            ),
            Restaurant(
                id="ue_34567",
                platform=Platform.UBER_EATS,
                platform_url="https://www.ubereats.com/store/sushi-zen",
                name="Sushi Zen",
                description="Fresh sushi and Japanese cuisine",
                cuisine_types=["Sushi", "Japanese"],
                address="321 Pine Rd",
                city=location.city,
                state=location.state,
                zip_code=location.zip_code,
                rating=4.8,
                review_count=890,
                delivery_time_min=30,
                delivery_time_max=45,
                delivery_fee=0.00,
                has_free_delivery=True,
                minimum_order=20.0,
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
            platform=Platform.UBER_EATS,
            categories=[
                MenuCategory(
                    name="Most Popular",
                    items=[
                        MenuItem(
                            id="ue_item_1",
                            platform=Platform.UBER_EATS,
                            restaurant_id=restaurant_id,
                            name="Classic Burger",
                            description="Half-pound beef patty, fresh toppings",
                            base_price=13.49,
                            is_popular=True,
                        ),
                        MenuItem(
                            id="ue_item_2",
                            platform=Platform.UBER_EATS,
                            restaurant_id=restaurant_id,
                            name="Cheese Fries",
                            description="Hand-cut fries with cheese sauce",
                            base_price=7.49,
                            is_popular=True,
                        ),
                    ],
                ),
            ],
        )
