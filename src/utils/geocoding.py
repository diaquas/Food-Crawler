"""Geocoding utilities for converting addresses to coordinates."""

from typing import Optional, Tuple
import httpx
import structlog

from src.models import Location, GeocodingResult
from src.core.config import settings

logger = structlog.get_logger()


async def geocode_address(address: str) -> Optional[GeocodingResult]:
    """
    Convert an address to geographic coordinates.

    Args:
        address: Full address string

    Returns:
        GeocodingResult with coordinates or None if geocoding fails
    """
    # Try Google Maps API if key is available
    if settings.google_maps_api_key:
        result = await _geocode_google(address)
        if result:
            return result

    # Fallback to Nominatim (OpenStreetMap) - free but rate-limited
    return await _geocode_nominatim(address)


async def _geocode_google(address: str) -> Optional[GeocodingResult]:
    """Geocode using Google Maps API."""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://maps.googleapis.com/maps/api/geocode/json",
                params={
                    "address": address,
                    "key": settings.google_maps_api_key,
                },
            )
            data = response.json()

            if data.get("status") == "OK" and data.get("results"):
                result = data["results"][0]
                location = result["geometry"]["location"]

                return GeocodingResult(
                    original_address=address,
                    normalized_address=result.get("formatted_address", address),
                    latitude=location["lat"],
                    longitude=location["lng"],
                    confidence=1.0,
                    source="google",
                )

    except Exception as e:
        logger.warning("Google geocoding failed", error=str(e))

    return None


async def _geocode_nominatim(address: str) -> Optional[GeocodingResult]:
    """Geocode using Nominatim (OpenStreetMap)."""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params={
                    "q": address,
                    "format": "json",
                    "limit": 1,
                },
                headers={
                    "User-Agent": "FoodCompare/1.0",
                },
            )
            data = response.json()

            if data:
                result = data[0]
                return GeocodingResult(
                    original_address=address,
                    normalized_address=result.get("display_name", address),
                    latitude=float(result["lat"]),
                    longitude=float(result["lon"]),
                    confidence=float(result.get("importance", 0.5)),
                    source="nominatim",
                )

    except Exception as e:
        logger.warning("Nominatim geocoding failed", error=str(e))

    return None


def calculate_distance_miles(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    """
    Calculate the distance between two points in miles.

    Uses the Haversine formula for accuracy.
    """
    from math import radians, cos, sin, sqrt, atan2

    R = 3959  # Earth's radius in miles

    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * atan2(sqrt(a), sqrt(1-a))

    return R * c


async def enrich_location(location: Location) -> Location:
    """
    Enrich a location with coordinates if not present.

    Args:
        location: Location object potentially missing coordinates

    Returns:
        Location with coordinates filled in
    """
    if location.latitude and location.longitude:
        return location

    result = await geocode_address(location.full_address)

    if result:
        location.latitude = result.latitude
        location.longitude = result.longitude

    return location
