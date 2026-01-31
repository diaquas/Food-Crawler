"""Location and delivery zone models."""

from typing import Optional, List
from pydantic import BaseModel, Field


class Location(BaseModel):
    """Geographic location for delivery."""

    address: str
    city: str
    state: str
    zip_code: str
    country: str = "US"
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    @property
    def full_address(self) -> str:
        """Full formatted address string."""
        return f"{self.address}, {self.city}, {self.state} {self.zip_code}"

    def to_coordinates(self) -> Optional[tuple[float, float]]:
        """Return coordinates as tuple if available."""
        if self.latitude and self.longitude:
            return (self.latitude, self.longitude)
        return None


class DeliveryZone(BaseModel):
    """Delivery zone information."""

    center: Location
    radius_miles: float = Field(default=5.0, ge=0.1, le=50.0)
    supported_platforms: List[str] = []

    def contains_location(self, lat: float, lon: float) -> bool:
        """Check if a location is within this delivery zone."""
        if not self.center.latitude or not self.center.longitude:
            return False

        # Haversine formula approximation for short distances
        from math import radians, cos, sin, sqrt, atan2

        R = 3959  # Earth's radius in miles

        lat1, lon1 = radians(self.center.latitude), radians(self.center.longitude)
        lat2, lon2 = radians(lat), radians(lon)

        dlat = lat2 - lat1
        dlon = lon2 - lon1

        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
        c = 2 * atan2(sqrt(a), sqrt(1-a))

        distance = R * c
        return distance <= self.radius_miles


class GeocodingResult(BaseModel):
    """Result from geocoding an address."""

    original_address: str
    normalized_address: str
    latitude: float
    longitude: float
    confidence: float = Field(ge=0.0, le=1.0)
    source: str = "unknown"
