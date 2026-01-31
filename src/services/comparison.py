"""Comparison engine for analyzing prices and fees across platforms."""

from typing import List, Dict, Optional, Any
from dataclasses import dataclass
import structlog

from src.models import (
    Platform,
    Restaurant,
    RestaurantMatch,
    MenuItem,
    MenuItemMatch,
    PriceInfo,
    PriceComparison,
    ComparisonResult,
    RestaurantComparison,
)

logger = structlog.get_logger()


@dataclass
class PlatformSummary:
    """Summary of pricing for a platform."""
    platform: Platform
    subtotal: float
    delivery_fee: float
    service_fee: float
    taxes: float
    total: float
    estimated_time_min: Optional[int]
    estimated_time_max: Optional[int]
    rating: Optional[float]
    has_promotion: bool = False
    promotion_savings: float = 0.0


class ComparisonEngine:
    """Engine for comparing restaurants and orders across platforms."""

    def __init__(self):
        self._logger = logger.bind(service="comparison_engine")

    def compare_restaurant(
        self,
        match: RestaurantMatch,
    ) -> RestaurantComparison:
        """
        Compare a matched restaurant across all available platforms.

        Args:
            match: RestaurantMatch object with data from multiple platforms

        Returns:
            RestaurantComparison with detailed analysis
        """
        delivery_fees = {}
        service_fees = {}
        minimum_orders = {}
        delivery_times = {}
        ratings = {}
        review_counts = {}
        promotions = {}

        for platform, restaurant in match.platforms.items():
            # Delivery fees
            if restaurant.delivery_fee is not None:
                delivery_fees[platform] = restaurant.delivery_fee

            # Estimated service fees (15% typical)
            service_fees[platform] = 0.15  # Will be applied to subtotal

            # Minimum orders
            if restaurant.minimum_order is not None:
                minimum_orders[platform] = restaurant.minimum_order

            # Delivery times
            if restaurant.delivery_time_min or restaurant.delivery_time_max:
                delivery_times[platform] = (
                    restaurant.delivery_time_min or 0,
                    restaurant.delivery_time_max or restaurant.delivery_time_min or 0,
                )

            # Ratings
            if restaurant.rating is not None:
                ratings[platform] = restaurant.rating

            if restaurant.review_count is not None:
                review_counts[platform] = restaurant.review_count

            # Promotions
            if restaurant.promotions:
                promotions[platform] = restaurant.promotions

        # Determine recommendation
        recommended_platform, recommendation_reason = self._determine_recommendation(
            match, delivery_fees, delivery_times, ratings, promotions
        )

        # Calculate potential savings
        potential_savings = 0.0
        if len(delivery_fees) > 1:
            min_fee = min(delivery_fees.values())
            max_fee = max(delivery_fees.values())
            potential_savings = max_fee - min_fee

        return RestaurantComparison(
            match=match,
            delivery_fees=delivery_fees,
            service_fees=service_fees,
            minimum_orders=minimum_orders,
            delivery_times=delivery_times,
            ratings=ratings,
            review_counts=review_counts,
            promotions=promotions,
            recommended_platform=recommended_platform,
            recommendation_reason=recommendation_reason,
            potential_savings=potential_savings,
        )

    def compare_order(
        self,
        match: RestaurantMatch,
        items: List[Dict[str, Any]],
        prices_by_platform: Dict[Platform, PriceInfo],
    ) -> ComparisonResult:
        """
        Compare a specific order across platforms.

        Args:
            match: RestaurantMatch for the restaurant
            items: List of items in the order
            prices_by_platform: Price breakdown from each platform

        Returns:
            ComparisonResult with full comparison
        """
        if not prices_by_platform:
            raise ValueError("No price information provided")

        # Create price comparison
        item_names = [item.get("name", "Unknown") for item in items]
        subtotal = items[0].get("price", 0) if items else 0  # Simplified

        price_comparison = PriceComparison(
            restaurant_name=match.canonical_name,
            item_names=item_names,
            subtotal=subtotal,
            platforms=prices_by_platform,
        )
        price_comparison.analyze()

        # Find best options
        best_price = None
        best_time = None
        min_total = float('inf')
        min_time = float('inf')

        for platform, price_info in prices_by_platform.items():
            total = price_info.total_before_tip
            if total < min_total:
                min_total = total
                best_price = (platform, price_info)

            restaurant = match.platforms.get(platform)
            if restaurant and restaurant.delivery_time_max:
                if restaurant.delivery_time_max < min_time:
                    min_time = restaurant.delivery_time_max
                    best_time = (platform, restaurant.delivery_time_max)

        # Calculate savings
        totals = [info.total_before_tip for info in prices_by_platform.values()]
        max_savings = max(totals) - min(totals) if len(totals) > 1 else 0
        max_savings_pct = (max_savings / max(totals) * 100) if max(totals) > 0 else 0

        # Determine best overall
        best_overall = self._determine_best_overall(
            match, prices_by_platform
        )

        return ComparisonResult(
            restaurant_name=match.canonical_name,
            restaurant_match=match,
            price_comparison=price_comparison,
            best_price=best_price,
            best_delivery_time=best_time,
            best_overall=best_overall,
            max_savings_amount=round(max_savings, 2),
            max_savings_percentage=round(max_savings_pct, 1),
        )

    def compare_menu_items(
        self,
        items_by_platform: Dict[Platform, List[MenuItem]],
    ) -> List[MenuItemMatch]:
        """
        Compare menu items across platforms to find the same items.

        Args:
            items_by_platform: Menu items from each platform

        Returns:
            List of MenuItemMatch objects for items found on multiple platforms
        """
        from fuzzywuzzy import fuzz

        matches = []
        all_items = []

        for platform, items in items_by_platform.items():
            for item in items:
                all_items.append((platform, item))

        used = set()

        for i, (platform_i, item_i) in enumerate(all_items):
            if i in used:
                continue

            group = {platform_i: item_i}
            used.add(i)

            for j, (platform_j, item_j) in enumerate(all_items[i+1:], start=i+1):
                if j in used or platform_j in group:
                    continue

                # Compare item names
                similarity = fuzz.token_sort_ratio(
                    item_i.name.lower(),
                    item_j.name.lower()
                )

                if similarity >= 80:  # 80% similarity threshold
                    group[platform_j] = item_j
                    used.add(j)

            if len(group) > 1:
                match = self._create_menu_item_match(group)
                matches.append(match)

        return matches

    def _create_menu_item_match(
        self,
        items: Dict[Platform, MenuItem],
    ) -> MenuItemMatch:
        """Create a MenuItemMatch from matched items."""
        prices = [item.effective_price for item in items.values()]

        lowest = min(prices)
        highest = max(prices)
        difference = highest - lowest

        best_platform = min(
            items.keys(),
            key=lambda p: items[p].effective_price
        )

        # Use the first item's name as canonical
        canonical_name = list(items.values())[0].name

        return MenuItemMatch(
            canonical_name=canonical_name,
            match_confidence=0.85,  # Could be more sophisticated
            platforms=items,
            lowest_price=lowest,
            highest_price=highest,
            price_difference=difference,
            best_price_platform=best_platform,
        )

    def _determine_recommendation(
        self,
        match: RestaurantMatch,
        delivery_fees: Dict[Platform, float],
        delivery_times: Dict[Platform, tuple],
        ratings: Dict[Platform, float],
        promotions: Dict[Platform, List[str]],
    ) -> tuple[Optional[Platform], Optional[str]]:
        """Determine the recommended platform and reason."""
        if not match.platforms:
            return None, None

        scores = {}

        for platform in match.platforms:
            score = 0.0
            reasons = []

            # Delivery fee (lower is better, max 40 points)
            if platform in delivery_fees:
                fee = delivery_fees[platform]
                if fee == 0:
                    score += 40
                    reasons.append("free delivery")
                elif fee <= 1.99:
                    score += 30
                    reasons.append("low delivery fee")
                elif fee <= 3.99:
                    score += 20
                else:
                    score += 10

            # Delivery time (faster is better, max 30 points)
            if platform in delivery_times:
                min_time, max_time = delivery_times[platform]
                avg_time = (min_time + max_time) / 2
                if avg_time <= 25:
                    score += 30
                    reasons.append("fastest delivery")
                elif avg_time <= 35:
                    score += 20
                elif avg_time <= 45:
                    score += 10

            # Rating (higher is better, max 20 points)
            if platform in ratings:
                rating = ratings[platform]
                score += (rating / 5.0) * 20
                if rating >= 4.5:
                    reasons.append("highest rated")

            # Promotions (max 10 points)
            if platform in promotions and promotions[platform]:
                score += 10
                reasons.append("has promotions")

            scores[platform] = (score, reasons)

        if not scores:
            return None, None

        best_platform = max(scores.keys(), key=lambda p: scores[p][0])
        reasons = scores[best_platform][1]

        reason = ", ".join(reasons[:2]) if reasons else "best overall value"

        return best_platform, f"Recommended for {reason}"

    def _determine_best_overall(
        self,
        match: RestaurantMatch,
        prices: Dict[Platform, PriceInfo],
    ) -> Optional[Platform]:
        """Determine the best overall platform considering all factors."""
        if not prices:
            return None

        scores = {}

        for platform, price_info in prices.items():
            score = 0.0

            # Price score (lower total = higher score)
            total = price_info.total_before_tip
            max_total = max(p.total_before_tip for p in prices.values())
            min_total = min(p.total_before_tip for p in prices.values())

            if max_total > min_total:
                price_score = 1 - ((total - min_total) / (max_total - min_total))
            else:
                price_score = 1.0

            score += price_score * 50  # 50% weight

            # Delivery time score
            restaurant = match.platforms.get(platform)
            if restaurant and restaurant.delivery_time_max:
                all_times = [
                    r.delivery_time_max
                    for r in match.platforms.values()
                    if r.delivery_time_max
                ]
                if all_times:
                    max_time = max(all_times)
                    min_time = min(all_times)
                    if max_time > min_time:
                        time_score = 1 - ((restaurant.delivery_time_max - min_time) / (max_time - min_time))
                    else:
                        time_score = 1.0
                    score += time_score * 30  # 30% weight

            # Rating score
            if restaurant and restaurant.rating:
                score += (restaurant.rating / 5.0) * 20  # 20% weight

            scores[platform] = score

        return max(scores.keys(), key=lambda p: scores[p])

    def generate_summary(
        self,
        comparison: ComparisonResult,
    ) -> Dict[str, Any]:
        """Generate a human-readable summary of the comparison."""
        platforms_summary = []

        for platform, price_info in comparison.price_comparison.platforms.items():
            restaurant = comparison.restaurant_match.platforms.get(platform)

            summary = {
                "platform": platform.display_name,
                "total": f"${price_info.total_before_tip:.2f}",
                "subtotal": f"${price_info.subtotal:.2f}",
                "delivery_fee": f"${price_info.delivery_fee:.2f}",
                "service_fee": f"${price_info.service_fee:.2f}",
                "taxes": f"${price_info.taxes:.2f}",
                "delivery_time": restaurant.delivery_time_display if restaurant else "Unknown",
                "rating": f"{restaurant.rating:.1f}" if restaurant and restaurant.rating else "N/A",
            }
            platforms_summary.append(summary)

        # Sort by total price
        platforms_summary.sort(key=lambda x: float(x["total"].replace("$", "")))

        return {
            "restaurant": comparison.restaurant_name,
            "best_price": {
                "platform": comparison.best_price[0].display_name if comparison.best_price else None,
                "total": f"${comparison.best_price[1].total_before_tip:.2f}" if comparison.best_price else None,
            },
            "potential_savings": f"${comparison.max_savings_amount:.2f}",
            "savings_percentage": f"{comparison.max_savings_percentage:.1f}%",
            "platforms": platforms_summary,
            "recommendation": comparison.best_overall.display_name if comparison.best_overall else None,
        }
