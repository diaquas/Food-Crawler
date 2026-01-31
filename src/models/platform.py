"""Platform models for delivery services."""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, HttpUrl


class Platform(str, Enum):
    """Supported food delivery platforms."""

    DOORDASH = "doordash"
    UBER_EATS = "uber_eats"
    GRUBHUB = "grubhub"
    SEAMLESS = "seamless"
    POSTMATES = "postmates"
    CAVIAR = "caviar"

    @property
    def display_name(self) -> str:
        """Human-readable platform name."""
        names = {
            Platform.DOORDASH: "DoorDash",
            Platform.UBER_EATS: "Uber Eats",
            Platform.GRUBHUB: "Grubhub",
            Platform.SEAMLESS: "Seamless",
            Platform.POSTMATES: "Postmates",
            Platform.CAVIAR: "Caviar",
        }
        return names.get(self, self.value.title())

    @property
    def base_url(self) -> str:
        """Base URL for the platform."""
        urls = {
            Platform.DOORDASH: "https://www.doordash.com",
            Platform.UBER_EATS: "https://www.ubereats.com",
            Platform.GRUBHUB: "https://www.grubhub.com",
            Platform.SEAMLESS: "https://www.seamless.com",
            Platform.POSTMATES: "https://postmates.com",
            Platform.CAVIAR: "https://www.trycaviar.com",
        }
        return urls.get(self, "")


class PlatformConfig(BaseModel):
    """Configuration for a delivery platform."""

    platform: Platform
    enabled: bool = True
    api_key: Optional[str] = None
    api_secret: Optional[str] = None
    rate_limit_per_minute: int = 60
    timeout_seconds: int = 30
    retry_attempts: int = 3
    use_scraping: bool = False  # Fallback to web scraping if API unavailable

    class Config:
        use_enum_values = True


class PlatformStatus(BaseModel):
    """Status information for a platform."""

    platform: Platform
    is_available: bool
    response_time_ms: Optional[float] = None
    last_checked: Optional[str] = None
    error_message: Optional[str] = None
