"""Uber Eats web scraper."""

import asyncio
from typing import Optional, List
import re

from src.models import Restaurant, Platform, Location
from .base import BaseScraper


class UberEatsScraper(BaseScraper):
    """Scraper for Uber Eats."""

    platform = Platform.UBER_EATS
    base_url = "https://www.ubereats.com"

    async def search_restaurants(
        self,
        location: Location,
        query: Optional[str] = None,
    ) -> List[Restaurant]:
        """Search for restaurants on Uber Eats."""
        self._logger.info("Starting Uber Eats search", address=location.address)

        try:
            # Navigate to Uber Eats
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

            self._logger.info("Uber Eats search complete", count=len(restaurants))
            return restaurants

        except Exception as e:
            self._logger.error("Uber Eats search failed", error=str(e))
            try:
                await self._take_screenshot("error")
            except:
                pass
            return []

    async def _enter_address(self, location: Location):
        """Enter the delivery address on Uber Eats."""
        self._logger.debug("Entering address")

        # Try to find address input or button
        address_buttons = [
            '[data-testid="location-typeahead-input"]',
            'input[placeholder*="Enter delivery address"]',
            'input[placeholder*="address"]',
            '[data-baseweb="input"] input',
            'button:has-text("Deliver to")',
            '[data-testid="delivery-address-button"]',
        ]

        # First, look for a button to click to open address input
        for selector in ['button:has-text("Enter delivery address")', 'button:has-text("Deliver to")', '[data-testid="delivery-selector"]']:
            try:
                element = await self._page.query_selector(selector)
                if element:
                    await element.click()
                    await asyncio.sleep(1)
                    break
            except:
                continue

        # Now find and fill the address input
        for selector in address_buttons:
            try:
                element = await self._page.query_selector(selector)
                if element:
                    tag = await element.evaluate("el => el.tagName.toLowerCase()")

                    if tag == "input":
                        await element.click()
                        await asyncio.sleep(0.5)
                        await element.fill("")

                        full_address = f"{location.address}, {location.city}, {location.state} {location.zip_code}"
                        await element.type(full_address, delay=50)
                        await asyncio.sleep(2)

                        # Click first suggestion
                        suggestion_selectors = [
                            '[data-testid="location-typeahead-option-0"]',
                            '[role="option"]:first-child',
                            'li[data-baseweb="menu-item"]:first-child',
                            'ul[role="listbox"] li:first-child',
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
            'input[type="search"]',
        ]

        # First try clicking search icon/button
        for selector in ['[data-testid="search-icon"]', 'button[aria-label="Search"]', 'a[href*="search"]']:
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
            '[data-testid="store-card"]',
            'a[href*="/store/"]',
            '[class*="StoreCard"]',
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

        # Multiple possible card selectors for Uber Eats
        card_selectors = [
            '[data-testid="store-card"]',
            'a[href*="/store/"]',
            'div[class*="StoreCard"]',
        ]

        cards = []
        for selector in card_selectors:
            cards = await self._page.query_selector_all(selector)
            if cards:
                # Filter to only get actual store links
                if selector == 'a[href*="/store/"]':
                    filtered = []
                    for card in cards:
                        href = await card.get_attribute("href")
                        if href and "/store/" in href and "?" not in href:
                            filtered.append(card)
                    cards = filtered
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
            name_selectors = ['h3', 'h4', '[class*="name"]', '[class*="title"]']
            for selector in name_selectors:
                try:
                    el = await card.query_selector(selector)
                    if el:
                        name = await el.text_content()
                        name = name.strip() if name else None
                        if name and len(name) > 1:
                            break
                except:
                    continue

            if not name:
                # Try getting from aria-label
                try:
                    label = await card.get_attribute("aria-label")
                    if label:
                        name = label.split(",")[0].strip()
                except:
                    pass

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

            # Get all text content for parsing
            all_text = ""
            try:
                all_text = await card.text_content()
            except:
                pass

            # Parse delivery fee from text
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
            rating_match = re.search(r'([\d.]+)\s*\(', all_text)
            if rating_match:
                rating = float(rating_match.group(1))

            # Parse review count
            review_count = None
            review_match = re.search(r'\((\d+[,\d]*)\+?\)', all_text)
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

            # Extract restaurant ID from URL
            restaurant_id = ""
            if url:
                match = re.search(r"/store/([^/?]+)", url)
                if match:
                    restaurant_id = f"ue_{match.group(1)}"

            # Check for free delivery indicator
            has_free_delivery = "free delivery" in all_text.lower() or delivery_fee == 0

            return Restaurant(
                id=restaurant_id or f"ue_{hash(name)}",
                platform=Platform.UBER_EATS,
                platform_url=url,
                name=name,
                delivery_fee=delivery_fee,
                delivery_time_min=time_min,
                delivery_time_max=time_max,
                rating=rating,
                review_count=review_count,
                image_url=image_url,
                has_free_delivery=has_free_delivery,
                is_open=True,
            )

        except Exception as e:
            self._logger.debug(f"Error parsing card: {e}")
            return None
