"""Restaurant matching service for finding same restaurants across platforms."""

from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
import re
from fuzzywuzzy import fuzz
import structlog

from src.models import Platform, Restaurant, RestaurantMatch

logger = structlog.get_logger()


@dataclass
class MatchScore:
    """Detailed match score breakdown."""
    name_score: float
    address_score: float
    cuisine_score: float
    location_score: float
    total_score: float

    @property
    def is_confident_match(self) -> bool:
        """Check if this is a confident match."""
        return self.total_score >= 0.75


class RestaurantMatcher:
    """Service for matching restaurants across different platforms."""

    # Thresholds for matching
    NAME_MATCH_THRESHOLD = 0.70
    ADDRESS_MATCH_THRESHOLD = 0.60
    OVERALL_MATCH_THRESHOLD = 0.65

    # Weights for different match components
    WEIGHTS = {
        "name": 0.50,
        "address": 0.25,
        "cuisine": 0.15,
        "location": 0.10,
    }

    # Common words to ignore in restaurant names
    IGNORE_WORDS = {
        "the", "a", "an", "restaurant", "cafe", "kitchen", "grill",
        "bar", "bistro", "eatery", "diner", "house", "place",
        "food", "express", "inc", "llc", "corp", "corporation",
    }

    # Common abbreviations and their expansions
    ABBREVIATIONS = {
        "st": "street",
        "ave": "avenue",
        "blvd": "boulevard",
        "rd": "road",
        "dr": "drive",
        "ln": "lane",
        "ct": "court",
        "pl": "place",
        "n": "north",
        "s": "south",
        "e": "east",
        "w": "west",
        "nyc": "new york",
        "ny": "new york",
        "la": "los angeles",
        "sf": "san francisco",
    }

    def __init__(self):
        self._logger = logger.bind(service="restaurant_matcher")

    def find_matches(
        self,
        restaurants_by_platform: Dict[Platform, List[Restaurant]],
        min_confidence: float = 0.65,
    ) -> Tuple[List[RestaurantMatch], List[Restaurant]]:
        """
        Find matching restaurants across platforms.

        Args:
            restaurants_by_platform: Dict mapping platform to list of restaurants
            min_confidence: Minimum confidence score for a match

        Returns:
            Tuple of (matched_restaurants, unmatched_restaurants)
        """
        all_restaurants = []
        for platform, restaurants in restaurants_by_platform.items():
            for r in restaurants:
                all_restaurants.append((platform, r))

        if not all_restaurants:
            return [], []

        # Group restaurants by potential matches
        matched_groups: List[List[Tuple[Platform, Restaurant]]] = []
        used_indices: set = set()

        for i, (platform_i, restaurant_i) in enumerate(all_restaurants):
            if i in used_indices:
                continue

            group = [(platform_i, restaurant_i)]
            used_indices.add(i)

            for j, (platform_j, restaurant_j) in enumerate(all_restaurants[i+1:], start=i+1):
                if j in used_indices:
                    continue

                # Don't match restaurants from the same platform
                if platform_j == platform_i:
                    continue

                # Check if already have this platform in the group
                group_platforms = [p for p, r in group]
                if platform_j in group_platforms:
                    continue

                match_score = self._calculate_match_score(restaurant_i, restaurant_j)

                if match_score.total_score >= min_confidence:
                    group.append((platform_j, restaurant_j))
                    used_indices.add(j)

            matched_groups.append(group)

        # Convert groups to RestaurantMatch objects
        matches = []
        unmatched = []

        for group in matched_groups:
            if len(group) > 1:
                # Create a match
                match = self._create_restaurant_match(group)
                matches.append(match)
            else:
                # Single restaurant, unmatched
                _, restaurant = group[0]
                unmatched.append(restaurant)

        self._logger.info(
            "Matching complete",
            total_restaurants=len(all_restaurants),
            matched_groups=len(matches),
            unmatched=len(unmatched),
        )

        return matches, unmatched

    def _calculate_match_score(self, r1: Restaurant, r2: Restaurant) -> MatchScore:
        """Calculate detailed match score between two restaurants."""
        # Name similarity
        name_score = self._compare_names(r1.name, r2.name)

        # Address similarity
        address_score = self._compare_addresses(r1, r2)

        # Cuisine similarity
        cuisine_score = self._compare_cuisines(r1.cuisine_types, r2.cuisine_types)

        # Location proximity
        location_score = self._compare_locations(r1, r2)

        # Calculate weighted total
        total_score = (
            name_score * self.WEIGHTS["name"] +
            address_score * self.WEIGHTS["address"] +
            cuisine_score * self.WEIGHTS["cuisine"] +
            location_score * self.WEIGHTS["location"]
        )

        return MatchScore(
            name_score=name_score,
            address_score=address_score,
            cuisine_score=cuisine_score,
            location_score=location_score,
            total_score=total_score,
        )

    def _normalize_name(self, name: str) -> str:
        """Normalize a restaurant name for comparison."""
        # Lowercase
        name = name.lower()

        # Remove special characters
        name = re.sub(r"[^\w\s]", " ", name)

        # Remove common words
        words = name.split()
        words = [w for w in words if w not in self.IGNORE_WORDS]

        # Sort words for order-independent matching
        return " ".join(sorted(words))

    def _compare_names(self, name1: str, name2: str) -> float:
        """Compare two restaurant names."""
        # Normalize both names
        norm1 = self._normalize_name(name1)
        norm2 = self._normalize_name(name2)

        # Use multiple fuzzy matching strategies
        scores = [
            fuzz.ratio(norm1, norm2) / 100,
            fuzz.partial_ratio(name1.lower(), name2.lower()) / 100,
            fuzz.token_sort_ratio(name1.lower(), name2.lower()) / 100,
            fuzz.token_set_ratio(name1.lower(), name2.lower()) / 100,
        ]

        # Return the highest score
        return max(scores)

    def _normalize_address(self, address: str) -> str:
        """Normalize an address for comparison."""
        if not address:
            return ""

        address = address.lower()

        # Expand abbreviations
        words = address.split()
        expanded = []
        for word in words:
            word = word.strip(".,")
            if word in self.ABBREVIATIONS:
                expanded.append(self.ABBREVIATIONS[word])
            else:
                expanded.append(word)

        # Remove common words and punctuation
        address = " ".join(expanded)
        address = re.sub(r"[^\w\s]", " ", address)
        address = re.sub(r"\s+", " ", address).strip()

        return address

    def _compare_addresses(self, r1: Restaurant, r2: Restaurant) -> float:
        """Compare addresses of two restaurants."""
        addr1 = r1.full_address or r1.address or ""
        addr2 = r2.full_address or r2.address or ""

        if not addr1 or not addr2:
            return 0.5  # Neutral if no address

        norm1 = self._normalize_address(addr1)
        norm2 = self._normalize_address(addr2)

        # Compare normalized addresses
        return fuzz.token_sort_ratio(norm1, norm2) / 100

    def _compare_cuisines(self, cuisines1: List[str], cuisines2: List[str]) -> float:
        """Compare cuisine types of two restaurants."""
        if not cuisines1 or not cuisines2:
            return 0.5  # Neutral if no cuisine info

        set1 = {c.lower() for c in cuisines1}
        set2 = {c.lower() for c in cuisines2}

        # Jaccard similarity
        intersection = len(set1 & set2)
        union = len(set1 | set2)

        if union == 0:
            return 0.5

        return intersection / union

    def _compare_locations(self, r1: Restaurant, r2: Restaurant) -> float:
        """Compare geographic locations of two restaurants."""
        if not (r1.latitude and r1.longitude and r2.latitude and r2.longitude):
            # Fall back to zip code comparison
            if r1.zip_code and r2.zip_code:
                return 1.0 if r1.zip_code == r2.zip_code else 0.3
            return 0.5  # Neutral

        # Calculate distance in miles using Haversine formula
        from math import radians, cos, sin, sqrt, atan2

        R = 3959  # Earth's radius in miles

        lat1, lon1 = radians(r1.latitude), radians(r1.longitude)
        lat2, lon2 = radians(r2.latitude), radians(r2.longitude)

        dlat = lat2 - lat1
        dlon = lon2 - lon1

        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
        c = 2 * atan2(sqrt(a), sqrt(1-a))

        distance = R * c

        # Score based on distance (1.0 for same location, 0.0 for >1 mile)
        if distance < 0.1:
            return 1.0
        elif distance < 0.3:
            return 0.8
        elif distance < 0.5:
            return 0.6
        elif distance < 1.0:
            return 0.3
        else:
            return 0.0

    def _create_restaurant_match(
        self,
        group: List[Tuple[Platform, Restaurant]],
    ) -> RestaurantMatch:
        """Create a RestaurantMatch from a group of matched restaurants."""
        platforms_dict = {platform: restaurant for platform, restaurant in group}

        # Choose canonical name (prefer DoorDash, then Uber Eats, etc.)
        platform_priority = [
            Platform.DOORDASH,
            Platform.UBER_EATS,
            Platform.GRUBHUB,
            Platform.SEAMLESS,
        ]

        canonical_restaurant = None
        for platform in platform_priority:
            if platform in platforms_dict:
                canonical_restaurant = platforms_dict[platform]
                break

        if not canonical_restaurant:
            canonical_restaurant = list(platforms_dict.values())[0]

        # Merge cuisine types
        all_cuisines = set()
        for restaurant in platforms_dict.values():
            all_cuisines.update(restaurant.cuisine_types)

        # Find best options
        best_price_platform = min(
            platforms_dict.keys(),
            key=lambda p: platforms_dict[p].delivery_fee or float('inf'),
        )

        best_time_platform = min(
            platforms_dict.keys(),
            key=lambda p: platforms_dict[p].delivery_time_max or float('inf'),
        )

        best_rating_platform = max(
            platforms_dict.keys(),
            key=lambda p: platforms_dict[p].rating or 0,
        )

        # Calculate match confidence (average pairwise score)
        confidence = self._calculate_group_confidence(group)

        return RestaurantMatch(
            canonical_name=canonical_restaurant.name,
            canonical_address=canonical_restaurant.full_address,
            cuisine_types=list(all_cuisines),
            match_confidence=confidence,
            platforms=platforms_dict,
            best_price_platform=best_price_platform,
            best_delivery_time_platform=best_time_platform,
            best_rating_platform=best_rating_platform,
        )

    def _calculate_group_confidence(
        self,
        group: List[Tuple[Platform, Restaurant]],
    ) -> float:
        """Calculate overall confidence for a match group."""
        if len(group) < 2:
            return 1.0

        scores = []
        for i, (_, r1) in enumerate(group):
            for j, (_, r2) in enumerate(group[i+1:], start=i+1):
                match_score = self._calculate_match_score(r1, r2)
                scores.append(match_score.total_score)

        return sum(scores) / len(scores) if scores else 0.0
