"""Base service class for platform integrations."""

from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any
import asyncio
import httpx
import structlog
from tenacity import retry, stop_after_attempt, wait_exponential

from src.models import (
    Platform,
    PlatformConfig,
    Restaurant,
    Menu,
    MenuItem,
    Location,
    PriceInfo,
    DeliveryFee,
)

logger = structlog.get_logger()


class BasePlatformService(ABC):
    """Abstract base class for food delivery platform services."""

    platform: Platform

    def __init__(self, config: Optional[PlatformConfig] = None):
        """Initialize the platform service."""
        self.config = config or PlatformConfig(platform=self.platform)
        self._client: Optional[httpx.AsyncClient] = None
        self._logger = logger.bind(platform=self.platform.value)

    async def __aenter__(self):
        """Async context manager entry."""
        await self._init_client()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self._close_client()

    async def _init_client(self) -> None:
        """Initialize the HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=self.config.timeout_seconds,
                headers=self._get_default_headers(),
            )

    async def _close_client(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    def _get_default_headers(self) -> Dict[str, str]:
        """Get default headers for API requests."""
        return {
            "User-Agent": "FoodCompare/1.0",
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
        }

    @abstractmethod
    async def search_restaurants(
        self,
        location: Location,
        query: Optional[str] = None,
        cuisine_types: Optional[List[str]] = None,
        **kwargs,
    ) -> List[Restaurant]:
        """
        Search for restaurants near a location.

        Args:
            location: Delivery location
            query: Optional search query (restaurant name, cuisine, etc.)
            cuisine_types: Optional list of cuisine types to filter by
            **kwargs: Additional platform-specific parameters

        Returns:
            List of Restaurant objects
        """
        pass

    @abstractmethod
    async def get_restaurant_details(
        self,
        restaurant_id: str,
    ) -> Optional[Restaurant]:
        """
        Get detailed information about a specific restaurant.

        Args:
            restaurant_id: Platform-specific restaurant ID

        Returns:
            Restaurant object or None if not found
        """
        pass

    @abstractmethod
    async def get_menu(
        self,
        restaurant_id: str,
    ) -> Optional[Menu]:
        """
        Get the full menu for a restaurant.

        Args:
            restaurant_id: Platform-specific restaurant ID

        Returns:
            Menu object or None if not found
        """
        pass

    @abstractmethod
    async def get_delivery_fee(
        self,
        restaurant_id: str,
        location: Location,
        subtotal: Optional[float] = None,
    ) -> Optional[DeliveryFee]:
        """
        Get delivery fee information.

        Args:
            restaurant_id: Platform-specific restaurant ID
            location: Delivery location
            subtotal: Optional order subtotal for fee calculation

        Returns:
            DeliveryFee object or None
        """
        pass

    @abstractmethod
    async def calculate_order_total(
        self,
        restaurant_id: str,
        items: List[Dict[str, Any]],
        location: Location,
    ) -> Optional[PriceInfo]:
        """
        Calculate the total price for an order.

        Args:
            restaurant_id: Platform-specific restaurant ID
            items: List of items with quantities
            location: Delivery location

        Returns:
            PriceInfo object with full price breakdown
        """
        pass

    async def is_available(self) -> bool:
        """Check if the platform service is available."""
        try:
            await self._init_client()
            response = await self._client.get(
                self.platform.base_url,
                timeout=5.0
            )
            return response.status_code == 200
        except Exception as e:
            self._logger.warning("Platform availability check failed", error=str(e))
            return False

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    async def _make_request(
        self,
        method: str,
        url: str,
        **kwargs,
    ) -> httpx.Response:
        """Make an HTTP request with retry logic."""
        await self._init_client()
        self._logger.debug("Making request", method=method, url=url)

        response = await self._client.request(method, url, **kwargs)
        response.raise_for_status()

        return response

    def _parse_restaurant(self, data: Dict[str, Any]) -> Restaurant:
        """Parse raw API data into a Restaurant object. Override in subclasses."""
        raise NotImplementedError("Subclasses must implement _parse_restaurant")

    def _parse_menu_item(self, data: Dict[str, Any]) -> MenuItem:
        """Parse raw API data into a MenuItem object. Override in subclasses."""
        raise NotImplementedError("Subclasses must implement _parse_menu_item")


class MockPlatformService(BasePlatformService):
    """Mock service for testing purposes."""

    platform = Platform.DOORDASH  # Default, will be overridden

    def __init__(self, platform: Platform, mock_data: Optional[Dict[str, Any]] = None):
        super().__init__()
        self.platform = platform
        self.mock_data = mock_data or {}

    async def search_restaurants(
        self,
        location: Location,
        query: Optional[str] = None,
        cuisine_types: Optional[List[str]] = None,
        **kwargs,
    ) -> List[Restaurant]:
        return self.mock_data.get("restaurants", [])

    async def get_restaurant_details(self, restaurant_id: str) -> Optional[Restaurant]:
        restaurants = self.mock_data.get("restaurants", [])
        for r in restaurants:
            if r.id == restaurant_id:
                return r
        return None

    async def get_menu(self, restaurant_id: str) -> Optional[Menu]:
        return self.mock_data.get("menus", {}).get(restaurant_id)

    async def get_delivery_fee(
        self,
        restaurant_id: str,
        location: Location,
        subtotal: Optional[float] = None,
    ) -> Optional[DeliveryFee]:
        return self.mock_data.get("delivery_fees", {}).get(restaurant_id)

    async def calculate_order_total(
        self,
        restaurant_id: str,
        items: List[Dict[str, Any]],
        location: Location,
    ) -> Optional[PriceInfo]:
        return self.mock_data.get("price_info", {}).get(restaurant_id)
