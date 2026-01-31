"""Application configuration."""

from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Environment
    environment: str = Field(default="development", alias="ENVIRONMENT")
    debug: bool = Field(default=True, alias="DEBUG")

    # API
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")

    # CORS
    cors_origins: List[str] = Field(
        default=["http://localhost:3000", "http://localhost:8000"],
        alias="CORS_ORIGINS",
    )

    # Platform API Keys (optional - for authenticated access)
    doordash_api_key: Optional[str] = Field(default=None, alias="DOORDASH_API_KEY")
    uber_eats_api_key: Optional[str] = Field(default=None, alias="UBER_EATS_API_KEY")
    grubhub_api_key: Optional[str] = Field(default=None, alias="GRUBHUB_API_KEY")

    # Rate Limiting
    rate_limit_per_minute: int = Field(default=60, alias="RATE_LIMIT_PER_MINUTE")

    # Caching
    cache_ttl_seconds: int = Field(default=300, alias="CACHE_TTL_SECONDS")
    redis_url: Optional[str] = Field(default=None, alias="REDIS_URL")

    # Geocoding
    google_maps_api_key: Optional[str] = Field(default=None, alias="GOOGLE_MAPS_API_KEY")

    # Logging
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    log_format: str = Field(default="json", alias="LOG_FORMAT")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


# Create global settings instance
settings = Settings()
