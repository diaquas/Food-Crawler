"""DoorDash web scraper."""

import asyncio
from typing import Optional, List
import re

from src.models import Restaurant, Platform, Location
from .base import BaseScraper


class DoorDashScraper(BaseScraper):
    """Scraper for DoorDash."""

    platform = Platform.DOORDASH
    base_url = "https://www.doordash.com"

    async def search_restaurants(
        self,
        location: Location,
        query: Optional[str] = None,
    ) -> List[Restaurant]:
        """Search for restaurants on DoorDash."""
        self._logger.info("Starting DoorDash search", address=location.address)

        try:
            # Navigate to DoorDash
            await self._page.goto(self.base_url, wait_until="domcontentloaded")
            await asyncio.sleep(2)  # Let page stabilize

            # Enter delivery address
            await self._enter_address(location)

            # If there's a search query, use it
            if query:
                await self._perform_search(query)

            # Wait for restaurant listings to load
            await self._wait_for_restaurants()

            # Scroll to load more
            await self._scroll_page(times=3, delay=1)

            # Parse restaurant cards
            restaurants = await self._parse_restaurant_cards()

            self._logger.info("DoorDash search complete", count=len(restaurants))
            return restaurants

        except Exception as e:
            self._logger.error("DoorDash search failed", error=str(e))
            # Take screenshot for debugging
            try:
                await self._take_screenshot("error")
            except:
                pass
            return []

    async def _enter_address(self, location: Location):
        """Enter the delivery address on DoorDash."""
        self._logger.debug("Entering address")

        # Look for address input - DoorDash has various layouts
        address_selectors = [
            '[data-testid="AddressModalInput"]',
            'input[placeholder*="address"]',
            'input[placeholder*="Address"]',
            '[data-testid="SearchInput"]',
            'input[aria-label*="address"]',
            '#location-typeahead-location-manager-input',
        ]

        # Try to find and click address button/input
        clicked = False
        for selector in ['[data-testid="AddressButton"]', '[data-testid="delivery-address"]', 'button:has-text("Enter your address")']:
            try:
                element = await self._page.query_selector(selector)
                if element:
                    await element.click()
                    clicked = True
                    await asyncio.sleep(1)
                    break
            except:
                continue

        # Find address input and enter address
        for selector in address_selectors:
            try:
                element = await self._page.query_selector(selector)
                if element:
                    await element.click()
                    await asyncio.sleep(0.5)

                    # Clear existing text and type address
                    await element.fill("")
                    full_address = f"{location.address}, {location.city}, {location.state} {location.zip_code}"
                    await element.type(full_address, delay=50)
                    await asyncio.sleep(2)  # Wait for suggestions

                    # Click first suggestion
                    suggestion_selectors = [
                        '[data-testid="AddressSuggestion"]',
                        '[role="option"]',
                        '.address-suggestion',
                        'li[data-index="0"]',
                    ]

                    for sug_selector in suggestion_selectors:
                        try:
                            suggestion = await self._page.query_selector(sug_selector)
                            if suggestion:
                                await suggestion.click()
                                await asyncio.sleep(2)
                                self._logger.debug("Address entered successfully")
                                return
                        except:
                            continue

                    # If no suggestion clicked, try pressing Enter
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
            '[data-testid="SearchInput"]',
            'input[placeholder*="Search"]',
            'input[placeholder*="search"]',
            '[aria-label="Search"]',
        ]

        for selector in search_selectors:
            try:
                element = await self._page.query_selector(selector)
                if element:
                    await element.click()
                    await asyncio.sleep(0.5)
                    await element.fill(query)
                    await asyncio.sleep(0.5)
                    await self._page.keyboard.press("Enter")
                    await asyncio.sleep(3)  # Wait for results
                    return
            except:
                continue

    async def _wait_for_restaurants(self):
        """Wait for restaurant listings to appear."""
        restaurant_selectors = [
            '[data-testid="StoreCard"]',
            '[data-testid="store-card"]',
            '.store-card',
            '[data-anchor-id*="Store"]',
        ]

        for selector in restaurant_selectors:
            try:
                await self._page.wait_for_selector(selector, timeout=10000)
                return
            except:
                continue

        # If no restaurants found, maybe still loading
        await asyncio.sleep(3)

    async def _parse_restaurant_cards(self) -> List[Restaurant]:
        """Parse restaurant cards from the page."""
        restaurants = []

        # Multiple possible card selectors
        card_selectors = [
            '[data-testid="StoreCard"]',
            '[data-testid="store-card"]',
            'a[href*="/store/"]',
        ]

        cards = []
        for selector in card_selectors:
            cards = await self._page.query_selector_all(selector)
            if cards:
                break

        self._logger.debug(f"Found {len(cards)} restaurant cards")

        for card in cards[:30]:  # Limit to first 30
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
                '[data-testid="StoreName"]',
                '[data-testid="store-name"]',
                'span[class*="StoreName"]',
                'h3',
                'h2',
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
                url = await card.get_attribute("href")
                if url and not url.startswith("http"):
                    url = f"{self.base_url}{url}"
            except:
                pass

            # Get delivery fee
            delivery_fee = None
            fee_selectors = [
                '[data-testid="DeliveryFee"]',
                'span:has-text("delivery")',
                'span:has-text("Delivery")',
            ]
            for selector in fee_selectors:
                try:
                    el = await card.query_selector(selector)
                    if el:
                        fee_text = await el.text_content()
                        delivery_fee = self._parse_price(fee_text)
                        if delivery_fee is not None:
                            break
                except:
                    continue

            # Get delivery time
            time_min, time_max = None, None
            time_selectors = [
                '[data-testid="DeliveryTime"]',
                'span:has-text("min")',
            ]
            for selector in time_selectors:
                try:
                    el = await card.query_selector(selector)
                    if el:
                        time_text = await el.text_content()
                        time_min, time_max = self._parse_time_range(time_text)
                        if time_min:
                            break
                except:
                    continue

            # Get rating
            rating = None
            review_count = None
            rating_selectors = [
                '[data-testid="Rating"]',
                'span:has-text("★")',
                '[class*="rating"]',
            ]
            for selector in rating_selectors:
                try:
                    el = await card.query_selector(selector)
                    if el:
                        rating_text = await el.text_content()
                        rating = self._parse_rating(rating_text)
                        review_count = self._parse_review_count(rating_text)
                        if rating:
                            break
                except:
                    continue

            # Get image
            image_url = None
            try:
                img = await card.query_selector("img")
                if img:
                    image_url = await img.get_attribute("src")
            except:
                pass

            # Extract restaurant ID from URL
            restaurant_id = ""
            if url:
                match = re.search(r"/store/([^/?]+)", url)
                if match:
                    restaurant_id = f"dd_{match.group(1)}"

            return Restaurant(
                id=restaurant_id or f"dd_{hash(name)}",
                platform=Platform.DOORDASH,
                platform_url=url,
                name=name,
                delivery_fee=delivery_fee,
                delivery_time_min=time_min,
                delivery_time_max=time_max,
                rating=rating,
                review_count=review_count,
                image_url=image_url,
                is_open=True,
            )

        except Exception as e:
            self._logger.debug(f"Error parsing card: {e}")
            return None
