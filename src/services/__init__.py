"""Services for the Food Delivery Comparison App."""

from .base import BasePlatformService
from .aggregator import RestaurantAggregator
from .comparison import ComparisonEngine
from .matcher import RestaurantMatcher

__all__ = [
    "BasePlatformService",
    "RestaurantAggregator",
    "ComparisonEngine",
    "RestaurantMatcher",
]
