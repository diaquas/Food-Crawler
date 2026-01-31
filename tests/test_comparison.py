"""Tests for the comparison engine."""

import pytest
from src.models import (
    Platform,
    Restaurant,
    RestaurantMatch,
    PriceInfo,
    MenuItem,
)
from src.services.comparison import ComparisonEngine


@pytest.fixture
def comparison_engine():
    """Create a ComparisonEngine instance."""
    return ComparisonEngine()


@pytest.fixture
def sample_restaurant_match():
    """Create a sample RestaurantMatch for testing."""
    return RestaurantMatch(
        canonical_name="Joe's Pizza",
        canonical_address="123 Main St, New York, NY",
        cuisine_types=["Pizza", "Italian"],
        match_confidence=0.92,
        platforms={
            Platform.DOORDASH: Restaurant(
                id="dd_1",
                platform=Platform.DOORDASH,
                name="Joe's Pizza",
                delivery_fee=2.99,
                delivery_time_min=25,
                delivery_time_max=35,
                rating=4.5,
                review_count=1250,
                promotions=["$5 off $25"],
            ),
            Platform.UBER_EATS: Restaurant(
                id="ue_1",
                platform=Platform.UBER_EATS,
                name="Joe's Pizza NYC",
                delivery_fee=2.49,
                delivery_time_min=20,
                delivery_time_max=30,
                rating=4.6,
                review_count=2100,
            ),
            Platform.GRUBHUB: Restaurant(
                id="gh_1",
                platform=Platform.GRUBHUB,
                name="Joes Pizza",
                delivery_fee=0.99,
                delivery_time_min=25,
                delivery_time_max=40,
                rating=4.4,
                review_count=1875,
                promotions=["Free delivery on $20+"],
            ),
        },
        best_price_platform=Platform.GRUBHUB,
        best_delivery_time_platform=Platform.UBER_EATS,
        best_rating_platform=Platform.UBER_EATS,
    )


@pytest.fixture
def sample_price_info():
    """Create sample PriceInfo for testing."""
    return {
        Platform.DOORDASH: PriceInfo(
            platform=Platform.DOORDASH,
            restaurant_id="dd_1",
            subtotal=25.00,
            delivery_fee=2.99,
            service_fee=3.75,
            taxes=2.77,
        ),
        Platform.UBER_EATS: PriceInfo(
            platform=Platform.UBER_EATS,
            restaurant_id="ue_1",
            subtotal=25.00,
            delivery_fee=2.49,
            service_fee=3.75,
            taxes=2.77,
        ),
        Platform.GRUBHUB: PriceInfo(
            platform=Platform.GRUBHUB,
            restaurant_id="gh_1",
            subtotal=25.00,
            delivery_fee=0.99,
            service_fee=2.50,
            taxes=2.41,
        ),
    }


class TestComparisonEngine:
    """Tests for ComparisonEngine."""

    def test_compare_restaurant(self, comparison_engine, sample_restaurant_match):
        """Test restaurant comparison."""
        comparison = comparison_engine.compare_restaurant(sample_restaurant_match)

        assert comparison.match == sample_restaurant_match
        assert len(comparison.delivery_fees) == 3
        assert comparison.potential_savings > 0
        assert comparison.recommended_platform is not None

    def test_compare_restaurant_delivery_fees(self, comparison_engine, sample_restaurant_match):
        """Test delivery fee comparison."""
        comparison = comparison_engine.compare_restaurant(sample_restaurant_match)

        assert comparison.delivery_fees[Platform.DOORDASH] == 2.99
        assert comparison.delivery_fees[Platform.UBER_EATS] == 2.49
        assert comparison.delivery_fees[Platform.GRUBHUB] == 0.99

    def test_compare_restaurant_recommendation(self, comparison_engine, sample_restaurant_match):
        """Test recommendation logic."""
        comparison = comparison_engine.compare_restaurant(sample_restaurant_match)

        # Grubhub should be recommended due to lowest fee and promotions
        assert comparison.recommended_platform is not None
        assert comparison.recommendation_reason is not None

    def test_compare_order(
        self,
        comparison_engine,
        sample_restaurant_match,
        sample_price_info,
    ):
        """Test order comparison."""
        items = [{"name": "Large Pizza", "price": 18.00, "quantity": 1}]

        result = comparison_engine.compare_order(
            sample_restaurant_match,
            items,
            sample_price_info,
        )

        assert result.restaurant_name == "Joe's Pizza"
        assert result.best_price is not None
        assert result.max_savings_amount > 0

    def test_compare_order_best_price(
        self,
        comparison_engine,
        sample_restaurant_match,
        sample_price_info,
    ):
        """Test best price detection."""
        items = [{"name": "Pizza", "price": 15.00, "quantity": 1}]

        result = comparison_engine.compare_order(
            sample_restaurant_match,
            items,
            sample_price_info,
        )

        # Grubhub should have the best price (lowest fees)
        assert result.best_price[0] == Platform.GRUBHUB

    def test_compare_menu_items(self, comparison_engine):
        """Test menu item comparison."""
        items_by_platform = {
            Platform.DOORDASH: [
                MenuItem(
                    id="dd_item_1",
                    platform=Platform.DOORDASH,
                    restaurant_id="dd_1",
                    name="Classic Burger",
                    base_price=12.99,
                ),
                MenuItem(
                    id="dd_item_2",
                    platform=Platform.DOORDASH,
                    restaurant_id="dd_1",
                    name="Cheese Fries",
                    base_price=6.99,
                ),
            ],
            Platform.UBER_EATS: [
                MenuItem(
                    id="ue_item_1",
                    platform=Platform.UBER_EATS,
                    restaurant_id="ue_1",
                    name="Classic Burger",
                    base_price=13.49,
                ),
                MenuItem(
                    id="ue_item_2",
                    platform=Platform.UBER_EATS,
                    restaurant_id="ue_1",
                    name="Cheese Fries",
                    base_price=7.49,
                ),
            ],
            Platform.GRUBHUB: [
                MenuItem(
                    id="gh_item_1",
                    platform=Platform.GRUBHUB,
                    restaurant_id="gh_1",
                    name="Classic Burger",
                    base_price=11.99,
                ),
            ],
        }

        matches = comparison_engine.compare_menu_items(items_by_platform)

        # Should find Classic Burger on all 3 platforms
        burger_match = None
        for match in matches:
            if "burger" in match.canonical_name.lower():
                burger_match = match
                break

        assert burger_match is not None
        assert len(burger_match.platforms) == 3
        assert burger_match.best_price_platform == Platform.GRUBHUB
        assert burger_match.lowest_price == 11.99
        assert burger_match.highest_price == 13.49

    def test_generate_summary(
        self,
        comparison_engine,
        sample_restaurant_match,
        sample_price_info,
    ):
        """Test summary generation."""
        items = [{"name": "Pizza", "price": 15.00, "quantity": 1}]

        result = comparison_engine.compare_order(
            sample_restaurant_match,
            items,
            sample_price_info,
        )

        summary = comparison_engine.generate_summary(result)

        assert summary["restaurant"] == "Joe's Pizza"
        assert "best_price" in summary
        assert "potential_savings" in summary
        assert "platforms" in summary
        assert len(summary["platforms"]) == 3


class TestPriceComparison:
    """Tests for price comparison functionality."""

    def test_total_calculation(self):
        """Test PriceInfo total calculation."""
        price_info = PriceInfo(
            platform=Platform.DOORDASH,
            restaurant_id="test",
            subtotal=20.00,
            delivery_fee=2.99,
            service_fee=3.00,
            small_order_fee=0.00,
            taxes=2.27,
        )

        assert price_info.total_fees == 5.99
        expected_total = 20.00 + 5.99 + 2.27
        assert abs(price_info.total_before_tip - expected_total) < 0.01

    def test_price_with_tip(self):
        """Test total with tip calculation."""
        price_info = PriceInfo(
            platform=Platform.UBER_EATS,
            restaurant_id="test",
            subtotal=25.00,
            delivery_fee=2.49,
            service_fee=3.75,
            taxes=2.77,
            suggested_tip=5.00,
        )

        total_with_tip = price_info.total_with_tip
        expected = 25.00 + 2.49 + 3.75 + 2.77 + 5.00

        assert abs(total_with_tip - expected) < 0.01

    def test_small_order_fee(self):
        """Test small order fee inclusion."""
        price_info = PriceInfo(
            platform=Platform.GRUBHUB,
            restaurant_id="test",
            subtotal=8.00,  # Below typical minimum
            delivery_fee=1.99,
            service_fee=0.80,
            small_order_fee=2.00,
            taxes=0.95,
        )

        assert price_info.total_fees == 4.79  # delivery + service + small order
