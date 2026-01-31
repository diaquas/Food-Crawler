"""Orchestrator to run all scrapers in parallel."""

import asyncio
from typing import List, Dict, Optional, Type
from datetime import datetime
import structlog

from src.models import (
    Platform,
    Location,
    Restaurant,
    RestaurantMatch,
    SearchResult,
    PlatformSearchResult,
)
from src.services.matcher import RestaurantMatcher
from .base import BaseScraper
from .doordash import DoorDashScraper
from .ubereats import UberEatsScraper
from .grubhub import GrubHubScraper, SeamlessScraper

logger = structlog.get_logger()


class ScraperOrchestrator:
    """
    Orchestrates multiple platform scrapers running in parallel.

    This is the main entry point for scraping. It:
    1. Launches scrapers for each platform concurrently
    2. Collects results from all platforms
    3. Matches restaurants across platforms
    4. Returns unified results
    """

    SCRAPER_CLASSES: Dict[Platform, Type[BaseScraper]] = {
        Platform.DOORDASH: DoorDashScraper,
        Platform.UBER_EATS: UberEatsScraper,
        Platform.GRUBHUB: GrubHubScraper,
        Platform.SEAMLESS: SeamlessScraper,
    }

    def __init__(
        self,
        platforms: Optional[List[Platform]] = None,
        headless: bool = True,
        timeout: int = 60000,
    ):
        """
        Initialize the orchestrator.

        Args:
            platforms: List of platforms to scrape. Defaults to all.
            headless: Run browsers in headless mode
            timeout: Timeout for scraping operations in milliseconds
        """
        self._logger = logger.bind(service="scraper_orchestrator")
        self._matcher = RestaurantMatcher()
        self.headless = headless
        self.timeout = timeout

        # Set platforms to scrape
        if platforms:
            self.platforms = [p for p in platforms if p in self.SCRAPER_CLASSES]
        else:
            self.platforms = list(self.SCRAPER_CLASSES.keys())

    async def search(
        self,
        location: Location,
        query: Optional[str] = None,
    ) -> SearchResult:
        """
        Search for restaurants across all platforms.

        Args:
            location: Delivery location
            query: Optional search query

        Returns:
            SearchResult with matched and unmatched restaurants
        """
        start_time = datetime.utcnow()
        self._logger.info(
            "Starting multi-platform search",
            platforms=[p.value for p in self.platforms],
            address=location.address,
            query=query,
        )

        # Create search tasks for all platforms
        tasks = []
        for platform in self.platforms:
            task = self._scrape_platform(platform, location, query)
            tasks.append(task)

        # Run all scrapers in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Process results
        platform_results: Dict[Platform, PlatformSearchResult] = {}
        restaurants_by_platform: Dict[Platform, List[Restaurant]] = {}

        for platform, result in zip(self.platforms, results):
            if isinstance(result, Exception):
                self._logger.error(
                    "Platform scrape failed",
                    platform=platform.value,
                    error=str(result),
                )
                platform_results[platform] = PlatformSearchResult(
                    platform=platform,
                    restaurants=[],
                    total_count=0,
                    success=False,
                    error_message=str(result),
                )
            else:
                platform_results[platform] = result
                if result.success:
                    restaurants_by_platform[platform] = result.restaurants

        # Match restaurants across platforms
        matched, unmatched = self._matcher.find_matches(restaurants_by_platform)

        # Calculate timing
        end_time = datetime.utcnow()
        search_time_ms = (end_time - start_time).total_seconds() * 1000

        total_restaurants = sum(len(r) for r in restaurants_by_platform.values())

        self._logger.info(
            "Multi-platform search complete",
            total_restaurants=total_restaurants,
            matched_count=len(matched),
            unmatched_count=len(unmatched),
            time_ms=search_time_ms,
        )

        return SearchResult(
            query=None,  # Will be set by caller
            platform_results=platform_results,
            matched_restaurants=matched,
            unmatched_restaurants=unmatched,
            total_restaurants=total_restaurants,
            platforms_searched=len(self.platforms),
            platforms_succeeded=len(restaurants_by_platform),
            search_time_ms=search_time_ms,
        )

    async def _scrape_platform(
        self,
        platform: Platform,
        location: Location,
        query: Optional[str],
    ) -> PlatformSearchResult:
        """
        Scrape a single platform.

        Args:
            platform: Platform to scrape
            location: Delivery location
            query: Optional search query

        Returns:
            PlatformSearchResult with restaurants found
        """
        start_time = datetime.utcnow()
        scraper_class = self.SCRAPER_CLASSES[platform]

        self._logger.debug("Starting platform scrape", platform=platform.value)

        try:
            scraper = scraper_class(headless=self.headless, timeout=self.timeout)

            async with scraper:
                restaurants = await scraper.search_restaurants(location, query)

            end_time = datetime.utcnow()
            search_time_ms = (end_time - start_time).total_seconds() * 1000

            self._logger.info(
                "Platform scrape complete",
                platform=platform.value,
                count=len(restaurants),
                time_ms=search_time_ms,
            )

            return PlatformSearchResult(
                platform=platform,
                restaurants=restaurants,
                total_count=len(restaurants),
                search_time_ms=search_time_ms,
                success=True,
            )

        except Exception as e:
            self._logger.error(
                "Platform scrape error",
                platform=platform.value,
                error=str(e),
            )
            return PlatformSearchResult(
                platform=platform,
                restaurants=[],
                total_count=0,
                success=False,
                error_message=str(e),
            )

    async def search_single_platform(
        self,
        platform: Platform,
        location: Location,
        query: Optional[str] = None,
    ) -> List[Restaurant]:
        """
        Search a single platform (useful for testing).

        Args:
            platform: Platform to search
            location: Delivery location
            query: Optional search query

        Returns:
            List of restaurants found
        """
        result = await self._scrape_platform(platform, location, query)
        return result.restaurants


async def run_search(
    address: str,
    city: str,
    state: str,
    zip_code: str,
    query: Optional[str] = None,
    platforms: Optional[List[Platform]] = None,
    headless: bool = True,
) -> SearchResult:
    """
    Convenience function to run a search.

    Args:
        address: Street address
        city: City
        state: State
        zip_code: ZIP code
        query: Optional search query
        platforms: Platforms to search (defaults to all)
        headless: Run in headless mode

    Returns:
        SearchResult with all findings
    """
    location = Location(
        address=address,
        city=city,
        state=state,
        zip_code=zip_code,
    )

    orchestrator = ScraperOrchestrator(
        platforms=platforms,
        headless=headless,
    )

    return await orchestrator.search(location, query)


# CLI entry point for testing
if __name__ == "__main__":
    import sys

    async def main():
        # Default test address
        address = sys.argv[1] if len(sys.argv) > 1 else "350 5th Ave"
        city = sys.argv[2] if len(sys.argv) > 2 else "New York"
        state = sys.argv[3] if len(sys.argv) > 3 else "NY"
        zip_code = sys.argv[4] if len(sys.argv) > 4 else "10118"
        query = sys.argv[5] if len(sys.argv) > 5 else None

        print(f"Searching for restaurants near {address}, {city}, {state} {zip_code}")
        if query:
            print(f"Query: {query}")

        result = await run_search(
            address=address,
            city=city,
            state=state,
            zip_code=zip_code,
            query=query,
            headless=False,  # Show browser for testing
        )

        print(f"\n{'='*60}")
        print(f"RESULTS")
        print(f"{'='*60}")
        print(f"Platforms searched: {result.platforms_searched}")
        print(f"Platforms succeeded: {result.platforms_succeeded}")
        print(f"Total restaurants: {result.total_restaurants}")
        print(f"Matched (multi-platform): {len(result.matched_restaurants)}")
        print(f"Unmatched (single platform): {len(result.unmatched_restaurants)}")
        print(f"Search time: {result.search_time_ms:.0f}ms")

        print(f"\n{'='*60}")
        print("MATCHED RESTAURANTS (available on multiple platforms)")
        print(f"{'='*60}")
        for match in result.matched_restaurants[:10]:
            print(f"\n{match.canonical_name}")
            for platform, restaurant in match.platforms.items():
                fee = f"${restaurant.delivery_fee:.2f}" if restaurant.delivery_fee else "?"
                time = f"{restaurant.delivery_time_min}-{restaurant.delivery_time_max}min" if restaurant.delivery_time_min else "?"
                rating = f"{restaurant.rating:.1f}" if restaurant.rating else "?"
                print(f"  {platform.value:12} | Fee: {fee:8} | Time: {time:12} | Rating: {rating}")

    asyncio.run(main())
