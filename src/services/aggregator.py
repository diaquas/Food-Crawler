"""Restaurant aggregator service for fetching from all platforms."""

import asyncio
from typing import List, Dict, Optional, Type
from datetime import datetime
import structlog

from src.models import (
    Platform,
    PlatformConfig,
    Location,
    Restaurant,
    RestaurantMatch,
    Menu,
    SearchQuery,
    SearchResult,
    PlatformSearchResult,
)
from src.services.base import BasePlatformService
from src.services.platforms import (
    DoorDashService,
    UberEatsService,
    GrubHubService,
    SeamlessService,
)
from src.services.matcher import RestaurantMatcher

logger = structlog.get_logger()


class RestaurantAggregator:
    """
    Aggregates restaurant data from multiple delivery platforms.

    This is the main orchestrator that:
    1. Queries all enabled platforms in parallel
    2. Matches restaurants across platforms
    3. Returns unified results with comparison data
    """

    # Platform service classes
    PLATFORM_SERVICES: Dict[Platform, Type[BasePlatformService]] = {
        Platform.DOORDASH: DoorDashService,
        Platform.UBER_EATS: UberEatsService,
        Platform.GRUBHUB: GrubHubService,
        Platform.SEAMLESS: SeamlessService,
    }

    def __init__(
        self,
        enabled_platforms: Optional[List[Platform]] = None,
        configs: Optional[Dict[Platform, PlatformConfig]] = None,
    ):
        """
        Initialize the aggregator.

        Args:
            enabled_platforms: List of platforms to query. Defaults to all.
            configs: Optional platform-specific configurations
        """
        self._logger = logger.bind(service="restaurant_aggregator")
        self._matcher = RestaurantMatcher()

        # Set enabled platforms
        if enabled_platforms:
            self.enabled_platforms = enabled_platforms
        else:
            self.enabled_platforms = list(self.PLATFORM_SERVICES.keys())

        # Store configs
        self.configs = configs or {}

        # Initialize services
        self._services: Dict[Platform, BasePlatformService] = {}

    def _get_service(self, platform: Platform) -> BasePlatformService:
        """Get or create a service instance for a platform."""
        if platform not in self._services:
            service_class = self.PLATFORM_SERVICES.get(platform)
            if not service_class:
                raise ValueError(f"No service available for platform: {platform}")

            config = self.configs.get(platform)
            self._services[platform] = service_class(config)

        return self._services[platform]

    async def search(
        self,
        query: SearchQuery,
    ) -> SearchResult:
        """
        Search for restaurants across all enabled platforms.

        Args:
            query: Search query parameters

        Returns:
            SearchResult with matched and unmatched restaurants
        """
        start_time = datetime.utcnow()

        # Determine which platforms to search
        platforms_to_search = query.platforms if query.platforms else self.enabled_platforms

        # Create location object
        location = Location(
            address=query.address,
            city=query.city or "",
            state=query.state or "",
            zip_code=query.zip_code or "",
            latitude=query.latitude,
            longitude=query.longitude,
        )

        # Search all platforms in parallel
        search_tasks = []
        for platform in platforms_to_search:
            if platform in self.PLATFORM_SERVICES:
                task = self._search_platform(platform, location, query)
                search_tasks.append(task)

        platform_results = await asyncio.gather(*search_tasks, return_exceptions=True)

        # Process results
        results_by_platform: Dict[Platform, PlatformSearchResult] = {}
        restaurants_by_platform: Dict[Platform, List[Restaurant]] = {}

        for result in platform_results:
            if isinstance(result, Exception):
                self._logger.error("Platform search failed", error=str(result))
                continue

            if isinstance(result, PlatformSearchResult):
                results_by_platform[result.platform] = result
                if result.success:
                    restaurants_by_platform[result.platform] = result.restaurants

        # Match restaurants across platforms
        matched, unmatched = self._matcher.find_matches(restaurants_by_platform)

        # Apply filters to matched restaurants
        matched = self._apply_filters(matched, query)

        # Sort results
        matched = self._sort_results(matched, query.sort_by)

        # Calculate timing
        end_time = datetime.utcnow()
        search_time_ms = (end_time - start_time).total_seconds() * 1000

        # Build result
        total_restaurants = sum(len(r) for r in restaurants_by_platform.values())

        return SearchResult(
            query=query,
            platform_results=results_by_platform,
            matched_restaurants=matched[:query.limit],
            unmatched_restaurants=unmatched[:query.limit],
            total_restaurants=total_restaurants,
            platforms_searched=len(platforms_to_search),
            platforms_succeeded=len(restaurants_by_platform),
            search_time_ms=search_time_ms,
        )

    async def _search_platform(
        self,
        platform: Platform,
        location: Location,
        query: SearchQuery,
    ) -> PlatformSearchResult:
        """Search a single platform."""
        start_time = datetime.utcnow()

        try:
            service = self._get_service(platform)

            async with service:
                restaurants = await service.search_restaurants(
                    location=location,
                    query=query.query,
                    cuisine_types=query.cuisine_types if query.cuisine_types else None,
                )

            end_time = datetime.utcnow()
            search_time_ms = (end_time - start_time).total_seconds() * 1000

            return PlatformSearchResult(
                platform=platform,
                restaurants=restaurants,
                total_count=len(restaurants),
                search_time_ms=search_time_ms,
                success=True,
            )

        except Exception as e:
            self._logger.error(
                "Platform search error",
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

    async def get_restaurant_comparison(
        self,
        restaurant_name: str,
        location: Location,
    ) -> Optional[RestaurantMatch]:
        """
        Get comparison data for a specific restaurant.

        Args:
            restaurant_name: Name of the restaurant to find
            location: Delivery location

        Returns:
            RestaurantMatch if found on multiple platforms
        """
        # Search for the restaurant on all platforms
        query = SearchQuery(
            address=location.address,
            city=location.city,
            state=location.state,
            zip_code=location.zip_code,
            query=restaurant_name,
        )

        result = await self.search(query)

        # Find the best match for the restaurant name
        from fuzzywuzzy import fuzz

        best_match = None
        best_score = 0

        for match in result.matched_restaurants:
            score = fuzz.ratio(
                restaurant_name.lower(),
                match.canonical_name.lower()
            )
            if score > best_score and score >= 70:
                best_score = score
                best_match = match

        return best_match

    async def get_menu_comparison(
        self,
        match: RestaurantMatch,
    ) -> Dict[Platform, Menu]:
        """
        Get menus from all platforms for a matched restaurant.

        Args:
            match: RestaurantMatch with platform-specific restaurant IDs

        Returns:
            Dict mapping platform to Menu
        """
        menu_tasks = []
        platforms = []

        for platform, restaurant in match.platforms.items():
            service = self._get_service(platform)
            task = self._get_menu_safe(service, restaurant.id)
            menu_tasks.append(task)
            platforms.append(platform)

        menus = await asyncio.gather(*menu_tasks, return_exceptions=True)

        result = {}
        for platform, menu in zip(platforms, menus):
            if isinstance(menu, Menu):
                result[platform] = menu
            elif isinstance(menu, Exception):
                self._logger.warning(
                    "Failed to get menu",
                    platform=platform.value,
                    error=str(menu),
                )

        return result

    async def _get_menu_safe(
        self,
        service: BasePlatformService,
        restaurant_id: str,
    ) -> Optional[Menu]:
        """Safely get a menu with error handling."""
        try:
            async with service:
                return await service.get_menu(restaurant_id)
        except Exception as e:
            self._logger.warning("Menu fetch failed", error=str(e))
            return None

    def _apply_filters(
        self,
        matches: List[RestaurantMatch],
        query: SearchQuery,
    ) -> List[RestaurantMatch]:
        """Apply search filters to matched restaurants."""
        filtered = []

        for match in matches:
            # Check if any platform meets the criteria
            passes_filter = False

            for platform, restaurant in match.platforms.items():
                # Max delivery fee filter
                if query.max_delivery_fee is not None:
                    if restaurant.delivery_fee and restaurant.delivery_fee > query.max_delivery_fee:
                        continue

                # Max delivery time filter
                if query.max_delivery_time is not None:
                    if restaurant.delivery_time_max and restaurant.delivery_time_max > query.max_delivery_time:
                        continue

                # Min rating filter
                if query.min_rating is not None:
                    if restaurant.rating and restaurant.rating < query.min_rating:
                        continue

                # Free delivery filter
                if query.free_delivery_only:
                    if restaurant.delivery_fee and restaurant.delivery_fee > 0:
                        continue

                # Open now filter
                if query.open_now:
                    if not restaurant.is_open:
                        continue

                passes_filter = True
                break

            if passes_filter:
                filtered.append(match)

        return filtered

    def _sort_results(
        self,
        matches: List[RestaurantMatch],
        sort_by: str,
    ) -> List[RestaurantMatch]:
        """Sort matched restaurants."""
        if sort_by == "price":
            # Sort by lowest delivery fee across platforms
            return sorted(
                matches,
                key=lambda m: min(
                    (r.delivery_fee or float('inf'))
                    for r in m.platforms.values()
                ),
            )

        elif sort_by == "delivery_time":
            # Sort by fastest delivery time
            return sorted(
                matches,
                key=lambda m: min(
                    (r.delivery_time_max or float('inf'))
                    for r in m.platforms.values()
                ),
            )

        elif sort_by == "rating":
            # Sort by highest rating
            return sorted(
                matches,
                key=lambda m: max(
                    (r.rating or 0)
                    for r in m.platforms.values()
                ),
                reverse=True,
            )

        # Default: sort by number of platforms (more = better match)
        return sorted(
            matches,
            key=lambda m: m.platform_count,
            reverse=True,
        )

    async def close(self):
        """Close all service connections."""
        for service in self._services.values():
            await service._close_client()
        self._services.clear()
