"""Tests for the restaurant matching service."""

import pytest
from src.models import Platform, Restaurant
from src.services.matcher import RestaurantMatcher


@pytest.fixture
def matcher():
    """Create a RestaurantMatcher instance."""
    return RestaurantMatcher()


@pytest.fixture
def sample_restaurants():
    """Create sample restaurants for testing."""
    return {
        Platform.DOORDASH: [
            Restaurant(
                id="dd_1",
                platform=Platform.DOORDASH,
                name="Joe's Pizza",
                address="123 Main St",
                city="New York",
                state="NY",
                zip_code="10001",
                cuisine_types=["Pizza", "Italian"],
                rating=4.5,
                delivery_fee=2.99,
                delivery_time_min=25,
                delivery_time_max=35,
            ),
            Restaurant(
                id="dd_2",
                platform=Platform.DOORDASH,
                name="Burger Palace",
                address="456 Oak Ave",
                city="New York",
                state="NY",
                zip_code="10001",
                cuisine_types=["Burgers", "American"],
                rating=4.3,
                delivery_fee=3.99,
                delivery_time_min=20,
                delivery_time_max=30,
            ),
        ],
        Platform.UBER_EATS: [
            Restaurant(
                id="ue_1",
                platform=Platform.UBER_EATS,
                name="Joe's Pizza NYC",
                address="123 Main Street",
                city="New York",
                state="NY",
                zip_code="10001",
                cuisine_types=["Pizza", "Italian"],
                rating=4.6,
                delivery_fee=2.49,
                delivery_time_min=20,
                delivery_time_max=30,
            ),
            Restaurant(
                id="ue_3",
                platform=Platform.UBER_EATS,
                name="Sushi Zen",
                address="789 Pine Rd",
                city="New York",
                state="NY",
                zip_code="10002",
                cuisine_types=["Sushi", "Japanese"],
                rating=4.8,
                delivery_fee=0.00,
                delivery_time_min=30,
                delivery_time_max=45,
            ),
        ],
        Platform.GRUBHUB: [
            Restaurant(
                id="gh_1",
                platform=Platform.GRUBHUB,
                name="Joes Pizza",
                address="123 Main St",
                city="New York",
                state="NY",
                zip_code="10001",
                cuisine_types=["Pizza"],
                rating=4.4,
                delivery_fee=0.99,
                delivery_time_min=25,
                delivery_time_max=40,
            ),
        ],
    }


class TestRestaurantMatcher:
    """Tests for RestaurantMatcher."""

    def test_find_matches_identifies_same_restaurant(self, matcher, sample_restaurants):
        """Test that the matcher correctly identifies the same restaurant across platforms."""
        matched, unmatched = matcher.find_matches(sample_restaurants)

        # Joe's Pizza should be matched across all three platforms
        joes_pizza_match = None
        for match in matched:
            if "joe" in match.canonical_name.lower() and "pizza" in match.canonical_name.lower():
                joes_pizza_match = match
                break

        assert joes_pizza_match is not None
        assert joes_pizza_match.platform_count >= 2  # Should be on at least 2 platforms

    def test_find_matches_identifies_unmatched(self, matcher, sample_restaurants):
        """Test that unmatched restaurants are correctly identified."""
        matched, unmatched = matcher.find_matches(sample_restaurants)

        # Sushi Zen should be unmatched (only on Uber Eats)
        sushi_in_unmatched = any(
            "sushi" in r.name.lower()
            for r in unmatched
        )
        assert sushi_in_unmatched

    def test_match_score_calculation(self, matcher):
        """Test match score calculation between two restaurants."""
        r1 = Restaurant(
            id="1",
            platform=Platform.DOORDASH,
            name="Joe's Pizza",
            address="123 Main St",
            city="New York",
            state="NY",
            zip_code="10001",
            cuisine_types=["Pizza", "Italian"],
        )

        r2 = Restaurant(
            id="2",
            platform=Platform.UBER_EATS,
            name="Joe's Pizza NYC",
            address="123 Main Street",
            city="New York",
            state="NY",
            zip_code="10001",
            cuisine_types=["Pizza"],
        )

        score = matcher._calculate_match_score(r1, r2)

        assert score.total_score > 0.6  # Should be a high match
        assert score.name_score > 0.7  # Names are similar
        assert score.address_score > 0.7  # Addresses are similar

    def test_name_normalization(self, matcher):
        """Test restaurant name normalization."""
        normalized = matcher._normalize_name("The Joe's Pizza Restaurant & Grill")

        # Should remove common words and special characters
        assert "the" not in normalized
        assert "restaurant" not in normalized
        assert "grill" not in normalized
        assert "joe" in normalized
        assert "pizza" in normalized

    def test_address_normalization(self, matcher):
        """Test address normalization."""
        normalized = matcher._normalize_address("123 Main St, New York, NY")

        # Should expand abbreviations
        assert "street" in normalized
        assert "st" not in normalized.split()

    def test_cuisine_comparison(self, matcher):
        """Test cuisine type comparison."""
        cuisines1 = ["Pizza", "Italian", "Fast Food"]
        cuisines2 = ["Pizza", "Italian"]

        score = matcher._compare_cuisines(cuisines1, cuisines2)

        assert score > 0.5  # Good overlap

    def test_empty_input(self, matcher):
        """Test handling of empty input."""
        matched, unmatched = matcher.find_matches({})

        assert len(matched) == 0
        assert len(unmatched) == 0

    def test_single_platform(self, matcher, sample_restaurants):
        """Test with only one platform."""
        single_platform = {Platform.DOORDASH: sample_restaurants[Platform.DOORDASH]}

        matched, unmatched = matcher.find_matches(single_platform)

        # All restaurants should be unmatched (no cross-platform matches possible)
        assert len(matched) == 0
        assert len(unmatched) == 2


class TestMatchScore:
    """Tests for MatchScore calculation."""

    def test_confident_match(self, matcher):
        """Test confident match detection."""
        r1 = Restaurant(
            id="1",
            platform=Platform.DOORDASH,
            name="Exact Match Restaurant",
            address="123 Main St",
            zip_code="10001",
            cuisine_types=["Pizza"],
        )

        r2 = Restaurant(
            id="2",
            platform=Platform.UBER_EATS,
            name="Exact Match Restaurant",
            address="123 Main St",
            zip_code="10001",
            cuisine_types=["Pizza"],
        )

        score = matcher._calculate_match_score(r1, r2)

        assert score.is_confident_match

    def test_low_confidence_match(self, matcher):
        """Test low confidence match detection."""
        r1 = Restaurant(
            id="1",
            platform=Platform.DOORDASH,
            name="Pizza Place",
            address="123 Main St",
            zip_code="10001",
            cuisine_types=["Pizza"],
        )

        r2 = Restaurant(
            id="2",
            platform=Platform.UBER_EATS,
            name="Burger Joint",
            address="456 Oak Ave",
            zip_code="10002",
            cuisine_types=["Burgers"],
        )

        score = matcher._calculate_match_score(r1, r2)

        assert not score.is_confident_match
