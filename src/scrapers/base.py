"""Base scraper class with common functionality."""

import asyncio
from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any
from datetime import datetime
import structlog
from playwright.async_api import async_playwright, Browser, BrowserContext, Page

from src.models import Restaurant, Platform, Location

logger = structlog.get_logger()


class BaseScraper(ABC):
    """Base class for all platform scrapers."""

    platform: Platform
    base_url: str

    def __init__(self, headless: bool = True, timeout: int = 30000):
        """
        Initialize the scraper.

        Args:
            headless: Run browser in headless mode (no visible window)
            timeout: Default timeout for page operations in milliseconds
        """
        self.headless = headless
        self.timeout = timeout
        self._playwright = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None
        self._logger = logger.bind(platform=self.platform.value)

    async def __aenter__(self):
        """Async context manager entry."""
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()

    async def start(self):
        """Start the browser."""
        self._playwright = await async_playwright().start()

        # Use Firefox - tends to have fewer bot detection issues
        self._browser = await self._playwright.firefox.launch(
            headless=self.headless,
        )

        # Create context with realistic settings
        self._context = await self._browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0",
            locale="en-US",
            timezone_id="America/New_York",
            geolocation=None,  # Will be set per-search
            permissions=["geolocation"],
        )

        # Add stealth scripts to avoid detection
        await self._context.add_init_script("""
            // Mask webdriver
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});

            // Mask automation flags
            window.chrome = { runtime: {} };
        """)

        self._page = await self._context.new_page()
        self._page.set_default_timeout(self.timeout)

        self._logger.info("Browser started")

    async def close(self):
        """Close the browser."""
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()
        self._logger.info("Browser closed")

    async def set_location(self, location: Location):
        """
        Set the delivery location.

        Args:
            location: The delivery location
        """
        if location.latitude and location.longitude:
            await self._context.set_geolocation({
                "latitude": location.latitude,
                "longitude": location.longitude,
            })

    async def _wait_and_click(self, selector: str, timeout: Optional[int] = None):
        """Wait for element and click it."""
        await self._page.wait_for_selector(selector, timeout=timeout or self.timeout)
        await self._page.click(selector)

    async def _wait_and_fill(self, selector: str, text: str, timeout: Optional[int] = None):
        """Wait for element and fill it with text."""
        await self._page.wait_for_selector(selector, timeout=timeout or self.timeout)
        await self._page.fill(selector, text)

    async def _wait_for_network_idle(self, timeout: Optional[int] = None):
        """Wait for network to be idle."""
        await self._page.wait_for_load_state("networkidle", timeout=timeout or self.timeout)

    async def _scroll_page(self, times: int = 3, delay: float = 0.5):
        """Scroll down the page to load more content."""
        for _ in range(times):
            await self._page.evaluate("window.scrollBy(0, window.innerHeight)")
            await asyncio.sleep(delay)

    async def _take_screenshot(self, name: str):
        """Take a screenshot for debugging."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = f"screenshots/{self.platform.value}_{name}_{timestamp}.png"
        await self._page.screenshot(path=path)
        self._logger.debug("Screenshot saved", path=path)

    async def _extract_text(self, selector: str, default: str = "") -> str:
        """Extract text from an element."""
        try:
            element = await self._page.query_selector(selector)
            if element:
                return (await element.text_content()).strip()
        except Exception:
            pass
        return default

    async def _extract_attribute(self, selector: str, attribute: str, default: str = "") -> str:
        """Extract an attribute from an element."""
        try:
            element = await self._page.query_selector(selector)
            if element:
                return await element.get_attribute(attribute) or default
        except Exception:
            pass
        return default

    def _parse_price(self, price_str: str) -> Optional[float]:
        """Parse a price string to float."""
        if not price_str:
            return None
        try:
            # Remove currency symbols and whitespace
            cleaned = price_str.replace("$", "").replace(",", "").strip()
            # Handle "Free" case
            if cleaned.lower() == "free":
                return 0.0
            return float(cleaned)
        except ValueError:
            return None

    def _parse_time_range(self, time_str: str) -> tuple[Optional[int], Optional[int]]:
        """Parse a time range string like '20-30 min' to (min, max)."""
        if not time_str:
            return None, None
        try:
            import re
            # Match patterns like "20-30 min", "20–30 min", "20 - 30 min"
            match = re.search(r"(\d+)\s*[-–]\s*(\d+)", time_str)
            if match:
                return int(match.group(1)), int(match.group(2))
            # Match single time like "30 min"
            match = re.search(r"(\d+)\s*min", time_str)
            if match:
                t = int(match.group(1))
                return t, t
        except Exception:
            pass
        return None, None

    def _parse_rating(self, rating_str: str) -> Optional[float]:
        """Parse a rating string to float."""
        if not rating_str:
            return None
        try:
            import re
            match = re.search(r"([\d.]+)", rating_str)
            if match:
                return float(match.group(1))
        except Exception:
            pass
        return None

    def _parse_review_count(self, review_str: str) -> Optional[int]:
        """Parse review count string to int."""
        if not review_str:
            return None
        try:
            import re
            # Match patterns like "(1,234)", "1234 ratings", "1.2k"
            cleaned = review_str.replace(",", "").replace("(", "").replace(")", "")
            if "k" in cleaned.lower():
                match = re.search(r"([\d.]+)", cleaned)
                if match:
                    return int(float(match.group(1)) * 1000)
            match = re.search(r"(\d+)", cleaned)
            if match:
                return int(match.group(1))
        except Exception:
            pass
        return None

    @abstractmethod
    async def search_restaurants(
        self,
        location: Location,
        query: Optional[str] = None,
    ) -> List[Restaurant]:
        """
        Search for restaurants at the given location.

        Args:
            location: Delivery location
            query: Optional search query (restaurant name or cuisine)

        Returns:
            List of restaurants found
        """
        pass

    @abstractmethod
    async def _enter_address(self, location: Location):
        """
        Enter the delivery address on the platform.

        Args:
            location: Delivery location
        """
        pass

    @abstractmethod
    async def _parse_restaurant_cards(self) -> List[Restaurant]:
        """
        Parse restaurant cards from the current page.

        Returns:
            List of parsed restaurants
        """
        pass
