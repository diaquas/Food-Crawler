"""Grubhub web scraper (also used for Seamless)."""

import asyncio
from typing import Optional, List
import re

from src.models import Restaurant, Platform, Location
from .base import BaseScraper


class GrubHubScraper(BaseScraper):
    """Scraper for Grubhub."""

    platform = Platform.GRUBHUB
    base_url = "https://www.grubhub.com"

    async def search_restaurants(
        self,
        location: Location,
        query: Optional[str] = None,
    ) -> List[Restaurant]:
        """Search for restaurants on Grubhub."""
        self._logger.info("Starting Grubhub search", address=location.address)

        try:
            # Navigate to Grubhub
            await self._page.goto(self.base_url, wait_until="domcontentloaded")
            await asyncio.sleep(2)

            # Enter delivery address
            await self._enter_address(location)

            # If there's a search query, use it
            if query:
                await self._perform_search(query)

            # Wait for restaurant listings
            await self._wait_for_restaurants()

            # Scroll to load more
            await self._scroll_page(times=3, delay=1)

            # Parse restaurant cards
            restaurants = await self._parse_restaurant_cards()

            self._logger.info("Grubhub search complete", count=len(restaurants))
            return restaurants

        except Exception as e:
            self._logger.error("Grubhub search failed", error=str(e))
            try:
                await self._take_screenshot("error")
            except:
                pass
            return []

    async def _enter_address(self, location: Location):
        """Enter the delivery address on Grubhub."""
        self._logger.debug("Entering address")

        # Grubhub address input selectors
        address_selectors = [
            'input[data-testid="address-input"]',
            'input[placeholder*="Enter an address"]',
            'input[placeholder*="address"]',
            '#address-input',
            'input[name="address"]',
        ]

        # First try clicking the address area
        for selector in ['[data-testid="address-input-container"]', 'button:has-text("Enter an address")', '.address-input-wrapper']:
            try:
                element = await self._page.query_selector(selector)
                if element:
                    await element.click()
                    await asyncio.sleep(1)
                    break
            except:
                continue

        # Find and fill address input
        for selector in address_selectors:
            try:
                element = await self._page.query_selector(selector)
                if element:
                    await element.click()
                    await asyncio.sleep(0.5)
                    await element.fill("")

                    full_address = f"{location.address}, {location.city}, {location.state} {location.zip_code}"
                    await element.type(full_address, delay=50)
                    await asyncio.sleep(2)

                    # Click first suggestion
                    suggestion_selectors = [
                        '[data-testid="address-suggestion-0"]',
                        '[data-testid="address-autocomplete-item"]',
                        '.address-suggestion:first-child',
                        '[role="option"]:first-child',
                        'li[data-testid*="suggestion"]',
                    ]

                    for sug_selector in suggestion_selectors:
                        try:
                            suggestion = await self._page.query_selector(sug_selector)
                            if suggestion:
                                await suggestion.click()
                                await asyncio.sleep(2)

                                # Grubhub might show a "Confirm" button
                                confirm = await self._page.query_selector('button:has-text("Find food")')
                                if confirm:
                                    await confirm.click()
                                    await asyncio.sleep(2)

                                self._logger.debug("Address entered successfully")
                                return
                        except:
                            continue

                    # Fallback: press Enter
                    await self._page.keyboard.press("Enter")
                    await asyncio.sleep(2)
                    return

            except Exception as e:
                self._logger.debug(f"Address selector {selector} failed: {e}")
                continue

        self._logger.warning("Could not find address input")

    async def _perform_search(self, query: str):
        """Perform a search for restaurants or cuisines."""
        self._logger.debug("Performing search", query=query)

        search_selectors = [
            '[data-testid="search-input"]',
            'input[placeholder*="Search"]',
            'input[aria-label*="Search"]',
            '#search-input',
        ]

        # First try clicking search icon
        for selector in ['[data-testid="search-icon"]', 'button[aria-label="Search"]', '.search-icon']:
            try:
                el = await self._page.query_selector(selector)
                if el:
                    await el.click()
                    await asyncio.sleep(1)
                    break
            except:
                continue

        for selector in search_selectors:
            try:
                element = await self._page.query_selector(selector)
                if element:
                    await element.click()
                    await asyncio.sleep(0.5)
                    await element.fill(query)
                    await asyncio.sleep(0.5)
                    await self._page.keyboard.press("Enter")
                    await asyncio.sleep(3)
                    return
            except:
                continue

    async def _wait_for_restaurants(self):
        """Wait for restaurant listings to appear."""
        selectors = [
            '[data-testid="restaurant-card"]',
            '.restaurant-card',
            'a[href*="/restaurant/"]',
            '[class*="RestaurantCard"]',
        ]

        for selector in selectors:
            try:
                await self._page.wait_for_selector(selector, timeout=10000)
                return
            except:
                continue

        await asyncio.sleep(3)

    async def _parse_restaurant_cards(self) -> List[Restaurant]:
        """Parse restaurant cards from the page."""
        restaurants = []

        card_selectors = [
            '[data-testid="restaurant-card"]',
            '.restaurant-card',
            'a[href*="/restaurant/"]',
        ]

        cards = []
        for selector in card_selectors:
            cards = await self._page.query_selector_all(selector)
            if cards:
                break

        self._logger.debug(f"Found {len(cards)} restaurant cards")

        for card in cards[:30]:
            try:
                restaurant = await self._parse_single_card(card)
                if restaurant:
                    restaurants.append(restaurant)
            except Exception as e:
                self._logger.debug(f"Failed to parse card: {e}")
                continue

        return restaurants

    async def _parse_single_card(self, card) -> Optional[Restaurant]:
        """Parse a single restaurant card."""
        try:
            # Get restaurant name
            name = None
            name_selectors = [
                '[data-testid="restaurant-name"]',
                '.restaurant-name',
                'h3',
                'h4',
            ]
            for selector in name_selectors:
                try:
                    el = await card.query_selector(selector)
                    if el:
                        name = await el.text_content()
                        name = name.strip() if name else None
                        if name:
                            break
                except:
                    continue

            if not name:
                return None

            # Get URL
            url = ""
            try:
                # Check if card itself is a link
                tag = await card.evaluate("el => el.tagName.toLowerCase()")
                if tag == "a":
                    url = await card.get_attribute("href")
                else:
                    link = await card.query_selector("a")
                    if link:
                        url = await link.get_attribute("href")

                if url and not url.startswith("http"):
                    url = f"{self.base_url}{url}"
            except:
                pass

            # Get all text for parsing
            all_text = ""
            try:
                all_text = await card.text_content()
            except:
                pass

            # Parse delivery fee
            delivery_fee = None
            fee_match = re.search(r'\$(\d+\.?\d*)\s*delivery', all_text, re.IGNORECASE)
            if fee_match:
                delivery_fee = float(fee_match.group(1))
            elif "free delivery" in all_text.lower():
                delivery_fee = 0.0

            # Parse delivery time
            time_min, time_max = None, None
            time_match = re.search(r'(\d+)\s*[-–]\s*(\d+)\s*min', all_text)
            if time_match:
                time_min, time_max = int(time_match.group(1)), int(time_match.group(2))
            else:
                time_match = re.search(r'(\d+)\s*min', all_text)
                if time_match:
                    t = int(time_match.group(1))
                    time_min, time_max = t, t

            # Parse rating
            rating = None
            rating_match = re.search(r'([\d.]+)\s*star', all_text, re.IGNORECASE)
            if rating_match:
                rating = float(rating_match.group(1))
            else:
                rating_match = re.search(r'★\s*([\d.]+)', all_text)
                if rating_match:
                    rating = float(rating_match.group(1))

            # Parse review count
            review_count = None
            review_match = re.search(r'(\d+[,\d]*)\s*ratings?', all_text, re.IGNORECASE)
            if review_match:
                review_count = int(review_match.group(1).replace(",", ""))

            # Get image
            image_url = None
            try:
                img = await card.query_selector("img")
                if img:
                    image_url = await img.get_attribute("src")
            except:
                pass

            # Check for promotions
            promotions = []
            promo_patterns = [
                r'(\$\d+\s*off)',
                r'(free delivery)',
                r'(\d+%\s*off)',
            ]
            for pattern in promo_patterns:
                match = re.search(pattern, all_text, re.IGNORECASE)
                if match:
                    promotions.append(match.group(1))

            # Extract restaurant ID from URL
            restaurant_id = ""
            if url:
                match = re.search(r"/restaurant/([^/?]+)", url)
                if match:
                    restaurant_id = f"gh_{match.group(1)}"

            return Restaurant(
                id=restaurant_id or f"gh_{hash(name)}",
                platform=self.platform,
                platform_url=url,
                name=name,
                delivery_fee=delivery_fee,
                delivery_time_min=time_min,
                delivery_time_max=time_max,
                rating=rating,
                review_count=review_count,
                image_url=image_url,
                has_free_delivery=delivery_fee == 0,
                promotions=promotions if promotions else None,
                is_open=True,
            )

        except Exception as e:
            self._logger.debug(f"Error parsing card: {e}")
            return None


class SeamlessScraper(GrubHubScraper):
    """Scraper for Seamless (shares Grubhub's infrastructure)."""

    platform = Platform.SEAMLESS
    base_url = "https://www.seamless.com"

    async def _parse_single_card(self, card) -> Optional[Restaurant]:
        """Parse a single restaurant card for Seamless."""
        restaurant = await super()._parse_single_card(card)
        if restaurant:
            # Update platform-specific fields
            restaurant.platform = Platform.SEAMLESS
            restaurant.id = restaurant.id.replace("gh_", "sl_")
            if restaurant.platform_url:
                restaurant.platform_url = restaurant.platform_url.replace(
                    "grubhub.com", "seamless.com"
                )
        return restaurant
