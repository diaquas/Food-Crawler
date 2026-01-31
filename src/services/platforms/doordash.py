"""DoorDash platform service implementation."""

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


class DoorDashService(BasePlatformService):
    """Service for interacting with DoorDash."""

    platform = Platform.DOORDASH

    # DoorDash GraphQL API endpoint
    API_BASE = "https://www.doordash.com"
    GRAPHQL_ENDPOINT = "https://www.doordash.com/graphql"

    # Common cuisine type mappings
    CUISINE_MAPPING = {
        "american": "American",
        "chinese": "Chinese",
        "mexican": "Mexican",
        "italian": "Italian",
        "japanese": "Japanese",
        "indian": "Indian",
        "thai": "Thai",
        "pizza": "Pizza",
        "burgers": "Burgers",
        "sushi": "Sushi",
        "healthy": "Healthy",
        "fast_food": "Fast Food",
    }

    def _get_default_headers(self) -> Dict[str, str]:
        """Get DoorDash-specific headers."""
        headers = super()._get_default_headers()
        headers.update({
            "Content-Type": "application/json",
            "Origin": "https://www.doordash.com",
            "Referer": "https://www.doordash.com/",
        })
        return headers

    async def search_restaurants(
        self,
        location: Location,
        query: Optional[str] = None,
        cuisine_types: Optional[List[str]] = None,
        **kwargs,
    ) -> List[Restaurant]:
        """Search for restaurants on DoorDash."""
        # Build GraphQL query for restaurant search
        graphql_query = self._build_search_query(location, query, cuisine_types)

        try:
            response = await self._make_request(
                "POST",
                self.GRAPHQL_ENDPOINT,
                json=graphql_query,
            )
            data = response.json()
            return self._parse_search_results(data)
        except Exception as e:
            self._logger.error("DoorDash search failed", error=str(e))
            # Return mock data for demonstration
            return self._get_mock_restaurants(location, query)

    def _build_search_query(
        self,
        location: Location,
        query: Optional[str],
        cuisine_types: Optional[List[str]],
    ) -> Dict[str, Any]:
        """Build GraphQL query for restaurant search."""
        variables = {
            "latitude": location.latitude or 40.7128,  # Default to NYC
            "longitude": location.longitude or -74.0060,
            "query": query or "",
            "filterIds": [],
            "sortOption": "RELEVANCE",
        }

        if cuisine_types:
            for cuisine in cuisine_types:
                if cuisine.lower() in self.CUISINE_MAPPING:
                    variables["filterIds"].append(cuisine.lower())

        return {
            "operationName": "SearchRestaurants",
            "variables": variables,
            "query": """
                query SearchRestaurants($latitude: Float!, $longitude: Float!, $query: String, $filterIds: [String!], $sortOption: String) {
                    search(lat: $latitude, lng: $longitude, query: $query, filterIds: $filterIds, sortOption: $sortOption) {
                        stores {
                            id
                            name
                            description
                            headerImage
                            averageRating
                            numRatings
                            deliveryFee
                            deliveryTime
                            distance
                            priceRange
                            cuisines
                            address {
                                street
                                city
                                state
                                zipCode
                            }
                        }
                    }
                }
            """,
        }

    def _parse_search_results(self, data: Dict[str, Any]) -> List[Restaurant]:
        """Parse DoorDash search results."""
        restaurants = []
        stores = data.get("data", {}).get("search", {}).get("stores", [])

        for store in stores:
            try:
                restaurant = self._parse_restaurant(store)
                restaurants.append(restaurant)
            except Exception as e:
                self._logger.warning("Failed to parse restaurant", error=str(e), store_id=store.get("id"))

        return restaurants

    def _parse_restaurant(self, data: Dict[str, Any]) -> Restaurant:
        """Parse a DoorDash store into a Restaurant."""
        address_data = data.get("address", {})

        # Parse delivery time range
        delivery_time = data.get("deliveryTime", "")
        time_min, time_max = self._parse_delivery_time(delivery_time)

        # Parse delivery fee
        delivery_fee = self._parse_delivery_fee(data.get("deliveryFee"))

        return Restaurant(
            id=str(data.get("id", "")),
            platform=Platform.DOORDASH,
            platform_url=f"{self.API_BASE}/store/{data.get('id')}",
            name=data.get("name", "Unknown"),
            description=data.get("description"),
            cuisine_types=data.get("cuisines", []),
            address=address_data.get("street"),
            city=address_data.get("city"),
            state=address_data.get("state"),
            zip_code=address_data.get("zipCode"),
            rating=data.get("averageRating"),
            review_count=data.get("numRatings"),
            delivery_time_min=time_min,
            delivery_time_max=time_max,
            delivery_fee=delivery_fee,
            is_open=True,
            accepts_orders=True,
            image_url=data.get("headerImage"),
            raw_data=data,
        )

    def _parse_delivery_time(self, time_str: str) -> tuple[Optional[int], Optional[int]]:
        """Parse delivery time string like '25-35 min' into (min, max)."""
        if not time_str:
            return None, None

        match = re.search(r"(\d+)\s*-\s*(\d+)", str(time_str))
        if match:
            return int(match.group(1)), int(match.group(2))

        match = re.search(r"(\d+)", str(time_str))
        if match:
            time = int(match.group(1))
            return time, time + 10

        return None, None

    def _parse_delivery_fee(self, fee_data: Any) -> Optional[float]:
        """Parse delivery fee from various formats."""
        if fee_data is None:
            return None

        if isinstance(fee_data, (int, float)):
            return float(fee_data) / 100 if fee_data > 100 else float(fee_data)

        if isinstance(fee_data, str):
            match = re.search(r"[\d.]+", fee_data)
            if match:
                return float(match.group())

        return None

    async def get_restaurant_details(self, restaurant_id: str) -> Optional[Restaurant]:
        """Get detailed restaurant information from DoorDash."""
        graphql_query = {
            "operationName": "GetStoreDetails",
            "variables": {"storeId": restaurant_id},
            "query": """
                query GetStoreDetails($storeId: ID!) {
                    store(id: $storeId) {
                        id
                        name
                        description
                        headerImage
                        averageRating
                        numRatings
                        deliveryFee
                        deliveryTime
                        distance
                        priceRange
                        cuisines
                        isOpen
                        address {
                            street
                            city
                            state
                            zipCode
                            latitude
                            longitude
                        }
                        operatingHours {
                            dayOfWeek
                            openTime
                            closeTime
                        }
                    }
                }
            """,
        }

        try:
            response = await self._make_request(
                "POST",
                self.GRAPHQL_ENDPOINT,
                json=graphql_query,
            )
            data = response.json()
            store = data.get("data", {}).get("store")
            if store:
                return self._parse_restaurant(store)
        except Exception as e:
            self._logger.error("Failed to get restaurant details", error=str(e))

        return None

    async def get_menu(self, restaurant_id: str) -> Optional[Menu]:
        """Get the menu for a DoorDash restaurant."""
        graphql_query = {
            "operationName": "GetStoreMenu",
            "variables": {"storeId": restaurant_id},
            "query": """
                query GetStoreMenu($storeId: ID!) {
                    store(id: $storeId) {
                        menu {
                            categories {
                                id
                                name
                                items {
                                    id
                                    name
                                    description
                                    price
                                    imageUrl
                                    isAvailable
                                    isPopular
                                    optionGroups {
                                        id
                                        name
                                        minSelections
                                        maxSelections
                                        options {
                                            id
                                            name
                                            price
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            """,
        }

        try:
            response = await self._make_request(
                "POST",
                self.GRAPHQL_ENDPOINT,
                json=graphql_query,
            )
            data = response.json()
            menu_data = data.get("data", {}).get("store", {}).get("menu", {})
            return self._parse_menu(restaurant_id, menu_data)
        except Exception as e:
            self._logger.error("Failed to get menu", error=str(e))
            return self._get_mock_menu(restaurant_id)

    def _parse_menu(self, restaurant_id: str, data: Dict[str, Any]) -> Menu:
        """Parse DoorDash menu data."""
        categories = []

        for cat_data in data.get("categories", []):
            items = []
            for item_data in cat_data.get("items", []):
                item = self._parse_menu_item(restaurant_id, item_data)
                items.append(item)

            category = MenuCategory(
                name=cat_data.get("name", "Other"),
                items=items,
            )
            categories.append(category)

        return Menu(
            restaurant_id=restaurant_id,
            platform=Platform.DOORDASH,
            categories=categories,
        )

    def _parse_menu_item(self, restaurant_id: str, data: Dict[str, Any]) -> MenuItem:
        """Parse a DoorDash menu item."""
        option_groups = []
        for og_data in data.get("optionGroups", []):
            options = [
                MenuItemOption(
                    name=opt.get("name", ""),
                    price_modifier=float(opt.get("price", 0)) / 100,
                )
                for opt in og_data.get("options", [])
            ]
            group = MenuItemOptionGroup(
                name=og_data.get("name", ""),
                min_selections=og_data.get("minSelections", 0),
                max_selections=og_data.get("maxSelections", 1),
                is_required=og_data.get("minSelections", 0) > 0,
                options=options,
            )
            option_groups.append(group)

        return MenuItem(
            id=str(data.get("id", "")),
            platform=Platform.DOORDASH,
            restaurant_id=restaurant_id,
            name=data.get("name", "Unknown Item"),
            description=data.get("description"),
            base_price=float(data.get("price", 0)) / 100,
            option_groups=option_groups,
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
        """Get delivery fee for a DoorDash order."""
        # In production, this would make an API call
        # For now, return estimated fees
        return DeliveryFee(
            platform=Platform.DOORDASH,
            base_fee=2.99,
            small_order_fee=2.00 if (subtotal or 0) < 12 else None,
            minimum_order=12.0,
            free_delivery_minimum=25.0,
        )

    async def calculate_order_total(
        self,
        restaurant_id: str,
        items: List[Dict[str, Any]],
        location: Location,
    ) -> Optional[PriceInfo]:
        """Calculate the total for a DoorDash order."""
        # Calculate subtotal
        subtotal = sum(
            item.get("price", 0) * item.get("quantity", 1)
            for item in items
        )

        # Get delivery fee
        delivery_fee_info = await self.get_delivery_fee(restaurant_id, location, subtotal)
        delivery_fee = delivery_fee_info.total_fee if delivery_fee_info else 3.99

        # Calculate service fee (typically 15% on DoorDash)
        service_fee = round(subtotal * 0.15, 2)

        # Small order fee
        small_order_fee = 2.00 if subtotal < 12 else 0

        # Estimated taxes (varies by location, using 8.875% for NYC)
        taxes = round((subtotal + service_fee) * 0.08875, 2)

        return PriceInfo(
            platform=Platform.DOORDASH,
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
                id="dd_12345",
                platform=Platform.DOORDASH,
                platform_url="https://www.doordash.com/store/12345",
                name="Joe's Pizza",
                description="Authentic New York style pizza",
                cuisine_types=["Pizza", "Italian"],
                address="123 Main St",
                city=location.city,
                state=location.state,
                zip_code=location.zip_code,
                rating=4.5,
                review_count=1250,
                delivery_time_min=25,
                delivery_time_max=35,
                delivery_fee=2.99,
                minimum_order=12.0,
                is_open=True,
            ),
            Restaurant(
                id="dd_23456",
                platform=Platform.DOORDASH,
                platform_url="https://www.doordash.com/store/23456",
                name="Burger Palace",
                description="Premium burgers and shakes",
                cuisine_types=["Burgers", "American"],
                address="456 Oak Ave",
                city=location.city,
                state=location.state,
                zip_code=location.zip_code,
                rating=4.3,
                review_count=890,
                delivery_time_min=20,
                delivery_time_max=30,
                delivery_fee=3.99,
                minimum_order=15.0,
                is_open=True,
            ),
            Restaurant(
                id="dd_34567",
                platform=Platform.DOORDASH,
                platform_url="https://www.doordash.com/store/34567",
                name="Thai Garden",
                description="Authentic Thai cuisine",
                cuisine_types=["Thai", "Asian"],
                address="789 Elm St",
                city=location.city,
                state=location.state,
                zip_code=location.zip_code,
                rating=4.7,
                review_count=560,
                delivery_time_min=30,
                delivery_time_max=45,
                delivery_fee=1.99,
                minimum_order=10.0,
                is_open=True,
            ),
        ]

        if query:
            query_lower = query.lower()
            return [r for r in mock_restaurants if query_lower in r.name.lower()]

        return mock_restaurants

    def _get_mock_menu(self, restaurant_id: str) -> Menu:
        """Return mock menu data for demonstration."""
        return Menu(
            restaurant_id=restaurant_id,
            platform=Platform.DOORDASH,
            categories=[
                MenuCategory(
                    name="Popular Items",
                    items=[
                        MenuItem(
                            id="item_1",
                            platform=Platform.DOORDASH,
                            restaurant_id=restaurant_id,
                            name="Classic Burger",
                            description="Angus beef patty with lettuce, tomato, onion",
                            base_price=12.99,
                            is_popular=True,
                        ),
                        MenuItem(
                            id="item_2",
                            platform=Platform.DOORDASH,
                            restaurant_id=restaurant_id,
                            name="Cheese Fries",
                            description="Crispy fries with melted cheddar",
                            base_price=6.99,
                            is_popular=True,
                        ),
                    ],
                ),
            ],
        )
