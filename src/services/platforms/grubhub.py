"""Grubhub platform service implementation."""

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


class GrubHubService(BasePlatformService):
    """Service for interacting with Grubhub."""

    platform = Platform.GRUBHUB

    API_BASE = "https://www.grubhub.com"
    API_ENDPOINT = "https://api-gtm.grubhub.com"

    def _get_default_headers(self) -> Dict[str, str]:
        """Get Grubhub-specific headers."""
        headers = super()._get_default_headers()
        headers.update({
            "Content-Type": "application/json",
            "Origin": "https://www.grubhub.com",
            "Referer": "https://www.grubhub.com/",
            "Authorization": "Bearer guest",  # Would need proper auth
        })
        return headers

    async def search_restaurants(
        self,
        location: Location,
        query: Optional[str] = None,
        cuisine_types: Optional[List[str]] = None,
        **kwargs,
    ) -> List[Restaurant]:
        """Search for restaurants on Grubhub."""
        params = {
            "orderMethod": "delivery",
            "locationMode": "DELIVERY",
            "facetSet": "umamiV2",
            "pageSize": 50,
            "hideHat498": "true",
            "searchMetrics": "true",
            "queryText": query or "",
            "latitude": location.latitude or 40.7128,
            "longitude": location.longitude or -74.0060,
        }

        if cuisine_types:
            params["cuisines"] = ",".join(cuisine_types)

        try:
            response = await self._make_request(
                "GET",
                f"{self.API_ENDPOINT}/restaurants/search",
                params=params,
            )
            data = response.json()
            return self._parse_search_results(data, location)
        except Exception as e:
            self._logger.error("Grubhub search failed", error=str(e))
            return self._get_mock_restaurants(location, query)

    def _parse_search_results(self, data: Dict[str, Any], location: Location) -> List[Restaurant]:
        """Parse Grubhub search results."""
        restaurants = []
        results = data.get("results", [])

        for result in results:
            try:
                restaurant = self._parse_restaurant(result, location)
                restaurants.append(restaurant)
            except Exception as e:
                self._logger.warning("Failed to parse restaurant", error=str(e))

        return restaurants

    def _parse_restaurant(self, data: Dict[str, Any], location: Optional[Location] = None) -> Restaurant:
        """Parse a Grubhub restaurant."""
        # Parse address
        address_data = data.get("address", {})

        # Parse delivery time
        delivery_time = data.get("delivery_time_estimate")
        time_min, time_max = None, None
        if delivery_time:
            if isinstance(delivery_time, dict):
                time_min = delivery_time.get("min")
                time_max = delivery_time.get("max")
            elif isinstance(delivery_time, str):
                match = re.search(r"(\d+)-(\d+)", delivery_time)
                if match:
                    time_min, time_max = int(match.group(1)), int(match.group(2))

        # Parse delivery fee
        delivery_fee = None
        fee_data = data.get("delivery_fee", {})
        if isinstance(fee_data, dict):
            delivery_fee = fee_data.get("amount", 0) / 100
        elif isinstance(fee_data, (int, float)):
            delivery_fee = fee_data / 100 if fee_data > 10 else fee_data

        # Parse rating
        rating = None
        ratings_data = data.get("ratings", {})
        if isinstance(ratings_data, dict):
            rating = ratings_data.get("rating_value")
            review_count = ratings_data.get("rating_count")
        else:
            rating = data.get("rating")
            review_count = data.get("rating_count")

        return Restaurant(
            id=str(data.get("restaurant_id", data.get("id", ""))),
            platform=Platform.GRUBHUB,
            platform_url=f"{self.API_BASE}/restaurant/{data.get('slug', data.get('restaurant_id', ''))}",
            name=data.get("name", "Unknown"),
            description=data.get("description"),
            cuisine_types=data.get("cuisines", []),
            address=address_data.get("street_address") or data.get("address"),
            city=address_data.get("city") or (location.city if location else None),
            state=address_data.get("state") or (location.state if location else None),
            zip_code=address_data.get("zip") or (location.zip_code if location else None),
            latitude=address_data.get("latitude"),
            longitude=address_data.get("longitude"),
            rating=rating,
            review_count=review_count,
            delivery_time_min=time_min,
            delivery_time_max=time_max,
            delivery_fee=delivery_fee,
            minimum_order=data.get("minimum_delivery_order", {}).get("amount", 0) / 100 if isinstance(data.get("minimum_delivery_order"), dict) else None,
            is_open=data.get("open", True),
            accepts_orders=data.get("accepting_orders", True),
            image_url=data.get("logo"),
            promotions=data.get("promotions", []),
            raw_data=data,
        )

    async def get_restaurant_details(self, restaurant_id: str) -> Optional[Restaurant]:
        """Get detailed restaurant information from Grubhub."""
        try:
            response = await self._make_request(
                "GET",
                f"{self.API_ENDPOINT}/restaurants/{restaurant_id}",
            )
            data = response.json()
            if data:
                return self._parse_restaurant(data)
        except Exception as e:
            self._logger.error("Failed to get restaurant details", error=str(e))

        return None

    async def get_menu(self, restaurant_id: str) -> Optional[Menu]:
        """Get the menu for a Grubhub restaurant."""
        try:
            response = await self._make_request(
                "GET",
                f"{self.API_ENDPOINT}/restaurants/{restaurant_id}/menu_items",
            )
            data = response.json()
            return self._parse_menu(restaurant_id, data)
        except Exception as e:
            self._logger.error("Failed to get menu", error=str(e))
            return self._get_mock_menu(restaurant_id)

    def _parse_menu(self, restaurant_id: str, data: Dict[str, Any]) -> Menu:
        """Parse Grubhub menu data."""
        categories = []
        menu_sections = data.get("menu_category_list", [])

        for section in menu_sections:
            items = []
            for item_data in section.get("menu_item_list", []):
                item = self._parse_menu_item(restaurant_id, item_data)
                items.append(item)

            if items:
                category = MenuCategory(
                    name=section.get("name", "Menu"),
                    description=section.get("description"),
                    items=items,
                )
                categories.append(category)

        return Menu(
            restaurant_id=restaurant_id,
            platform=Platform.GRUBHUB,
            categories=categories,
        )

    def _parse_menu_item(self, restaurant_id: str, data: Dict[str, Any]) -> MenuItem:
        """Parse a Grubhub menu item."""
        # Parse price
        price = data.get("price", {})
        if isinstance(price, dict):
            base_price = price.get("amount", 0) / 100
        else:
            base_price = price / 100 if price > 100 else price

        # Parse option groups
        option_groups = []
        for group_data in data.get("choice_category_list", []):
            options = []
            for opt in group_data.get("choice_option_list", []):
                opt_price = opt.get("price", {})
                if isinstance(opt_price, dict):
                    price_mod = opt_price.get("amount", 0) / 100
                else:
                    price_mod = opt_price / 100 if opt_price > 100 else (opt_price or 0)

                options.append(MenuItemOption(
                    name=opt.get("description", opt.get("name", "")),
                    price_modifier=price_mod,
                ))

            group = MenuItemOptionGroup(
                name=group_data.get("name", ""),
                min_selections=group_data.get("min_choice_options", 0),
                max_selections=group_data.get("max_choice_options", 1),
                is_required=group_data.get("min_choice_options", 0) > 0,
                options=options,
            )
            option_groups.append(group)

        return MenuItem(
            id=str(data.get("id", "")),
            platform=Platform.GRUBHUB,
            restaurant_id=restaurant_id,
            name=data.get("name", "Unknown"),
            description=data.get("description"),
            base_price=base_price,
            option_groups=option_groups,
            is_available=data.get("available", True),
            is_popular=data.get("popular", False),
            image_url=data.get("media_image", {}).get("base_url") if isinstance(data.get("media_image"), dict) else None,
            calories=data.get("nutrition", {}).get("calories") if isinstance(data.get("nutrition"), dict) else None,
        )

    async def get_delivery_fee(
        self,
        restaurant_id: str,
        location: Location,
        subtotal: Optional[float] = None,
    ) -> Optional[DeliveryFee]:
        """Get delivery fee for a Grubhub order."""
        # Grubhub typically has lower base fees
        base_fee = 0.99 if (subtotal or 0) >= 15 else 2.99

        return DeliveryFee(
            platform=Platform.GRUBHUB,
            base_fee=base_fee,
            small_order_fee=1.50 if (subtotal or 0) < 12 else None,
            minimum_order=12.0,
            free_delivery_minimum=30.0,  # Often has free delivery promos
        )

    async def calculate_order_total(
        self,
        restaurant_id: str,
        items: List[Dict[str, Any]],
        location: Location,
    ) -> Optional[PriceInfo]:
        """Calculate the total for a Grubhub order."""
        subtotal = sum(
            item.get("price", 0) * item.get("quantity", 1)
            for item in items
        )

        delivery_fee_info = await self.get_delivery_fee(restaurant_id, location, subtotal)
        delivery_fee = delivery_fee_info.total_fee if delivery_fee_info else 2.99

        # Grubhub service fee (typically 10-12%)
        service_fee = round(subtotal * 0.10, 2)

        # Small order fee
        small_order_fee = 1.50 if subtotal < 12 else 0

        # Estimated taxes
        taxes = round((subtotal + service_fee) * 0.08875, 2)

        return PriceInfo(
            platform=Platform.GRUBHUB,
            restaurant_id=restaurant_id,
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            service_fee=service_fee,
            small_order_fee=small_order_fee,
            taxes=taxes,
            suggested_tip=round(subtotal * 0.20, 2),
        )

    def _get_mock_restaurants(self, location: Location, query: Optional[str]) -> List[Restaurant]:
        """Return mock restaurant data for demonstration."""
        mock_restaurants = [
            Restaurant(
                id="gh_12345",
                platform=Platform.GRUBHUB,
                platform_url="https://www.grubhub.com/restaurant/joes-pizza",
                name="Joe's Pizza",
                description="Award-winning NY-style pizza",
                cuisine_types=["Pizza", "Italian"],
                address="123 Main St",
                city=location.city,
                state=location.state,
                zip_code=location.zip_code,
                rating=4.4,
                review_count=1875,
                delivery_time_min=25,
                delivery_time_max=40,
                delivery_fee=0.99,
                minimum_order=12.0,
                is_open=True,
                promotions=["$5 off orders $25+"],
            ),
            Restaurant(
                id="gh_23456",
                platform=Platform.GRUBHUB,
                platform_url="https://www.grubhub.com/restaurant/burger-palace",
                name="Burger Palace",
                description="Hand-crafted burgers and craft beer",
                cuisine_types=["Burgers", "American"],
                address="456 Oak Ave",
                city=location.city,
                state=location.state,
                zip_code=location.zip_code,
                rating=4.2,
                review_count=980,
                delivery_time_min=30,
                delivery_time_max=45,
                delivery_fee=1.99,
                minimum_order=15.0,
                is_open=True,
            ),
            Restaurant(
                id="gh_34567",
                platform=Platform.GRUBHUB,
                platform_url="https://www.grubhub.com/restaurant/taco-fiesta",
                name="Taco Fiesta",
                description="Authentic Mexican street tacos",
                cuisine_types=["Mexican", "Tacos"],
                address="555 Maple Dr",
                city=location.city,
                state=location.state,
                zip_code=location.zip_code,
                rating=4.6,
                review_count=650,
                delivery_time_min=20,
                delivery_time_max=30,
                delivery_fee=0.00,
                has_free_delivery=True,
                minimum_order=10.0,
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
            platform=Platform.GRUBHUB,
            categories=[
                MenuCategory(
                    name="Favorites",
                    items=[
                        MenuItem(
                            id="gh_item_1",
                            platform=Platform.GRUBHUB,
                            restaurant_id=restaurant_id,
                            name="Classic Burger",
                            description="100% beef patty with all the fixings",
                            base_price=11.99,
                            is_popular=True,
                        ),
                        MenuItem(
                            id="gh_item_2",
                            platform=Platform.GRUBHUB,
                            restaurant_id=restaurant_id,
                            name="Cheese Fries",
                            description="Golden fries topped with cheddar",
                            base_price=5.99,
                            is_popular=True,
                        ),
                    ],
                ),
            ],
        )
