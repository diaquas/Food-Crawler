"""Menu and menu item models."""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

from .platform import Platform


class MenuItemOption(BaseModel):
    """Option for customizing a menu item."""

    name: str
    price_modifier: float = 0.0  # Additional cost
    is_default: bool = False
    is_available: bool = True


class MenuItemOptionGroup(BaseModel):
    """Group of options (e.g., "Choose your size", "Add toppings")."""

    name: str
    description: Optional[str] = None
    min_selections: int = 0
    max_selections: int = 1
    is_required: bool = False
    options: List[MenuItemOption] = []


class MenuItem(BaseModel):
    """A single menu item."""

    # Identifiers
    id: str
    platform: Platform
    restaurant_id: str

    # Basic info
    name: str
    description: Optional[str] = None
    category: Optional[str] = None

    # Pricing
    base_price: float = Field(ge=0.0)
    discounted_price: Optional[float] = None

    # Customization
    option_groups: List[MenuItemOptionGroup] = []

    # Availability
    is_available: bool = True
    is_popular: bool = False
    is_new: bool = False

    # Dietary info
    is_vegetarian: bool = False
    is_vegan: bool = False
    is_gluten_free: bool = False
    calories: Optional[int] = None
    allergens: List[str] = []

    # Images
    image_url: Optional[str] = None

    # Metadata
    raw_data: Optional[Dict[str, Any]] = None

    @property
    def effective_price(self) -> float:
        """Get the current effective price."""
        return self.discounted_price if self.discounted_price else self.base_price

    @property
    def has_discount(self) -> bool:
        """Check if item is discounted."""
        return self.discounted_price is not None and self.discounted_price < self.base_price


class MenuCategory(BaseModel):
    """A category of menu items."""

    name: str
    description: Optional[str] = None
    items: List[MenuItem] = []
    sort_order: int = 0


class Menu(BaseModel):
    """Complete menu for a restaurant on a specific platform."""

    restaurant_id: str
    platform: Platform
    categories: List[MenuCategory] = []

    @property
    def all_items(self) -> List[MenuItem]:
        """Get all menu items across categories."""
        items = []
        for category in self.categories:
            items.extend(category.items)
        return items

    @property
    def item_count(self) -> int:
        """Total number of menu items."""
        return sum(len(cat.items) for cat in self.categories)

    def find_item_by_name(self, name: str) -> Optional[MenuItem]:
        """Find a menu item by name (case-insensitive)."""
        name_lower = name.lower()
        for item in self.all_items:
            if item.name.lower() == name_lower:
                return item
        return None


class MenuItemMatch(BaseModel):
    """A menu item matched across multiple platforms."""

    canonical_name: str
    match_confidence: float = Field(ge=0.0, le=1.0)

    # Item from each platform
    platforms: Dict[Platform, MenuItem] = {}

    # Price comparison
    lowest_price: float
    highest_price: float
    price_difference: float
    best_price_platform: Platform

    @property
    def savings_percentage(self) -> float:
        """Calculate potential savings percentage."""
        if self.highest_price == 0:
            return 0.0
        return ((self.highest_price - self.lowest_price) / self.highest_price) * 100
