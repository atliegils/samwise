"""
Location utility tools: reverse geocoding via OpenStreetMap Nominatim.

Provides Sam with the ability to translate raw GPS coordinates into
human-readable addresses (street, city, country).
"""

import json
import math
import requests

# Nominatim (OpenStreetMap) — free, no API key required.
# Terms: max 1 req/sec, identify with a User-Agent.
NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"
USER_AGENT = "SamPersonalAgent/1.0"


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Returns the great-circle distance in metres between two WGS-84 points."""
    R = 6_371_000  # Earth radius in metres
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)

    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def reverse_geocode(lat: float, lon: float) -> str:
    """
    Converts GPS coordinates to a human-readable address using
    OpenStreetMap Nominatim. Returns a formatted string with street,
    city, and country — or an error message on failure.
    """
    try:
        resp = requests.get(
            NOMINATIM_URL,
            params={"lat": lat, "lon": lon, "format": "jsonv2", "addressdetails": 1},
            headers={"User-Agent": USER_AGENT},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()

        address = data.get("address", {})
        display = data.get("display_name", "Unknown location")

        # Build a concise summary from structured fields
        parts = []
        street = address.get("road") or address.get("pedestrian") or address.get("footway")
        house = address.get("house_number")
        if street:
            parts.append(f"{street} {house}" if house else street)

        neighbourhood = address.get("neighbourhood") or address.get("suburb") or address.get("quarter")
        if neighbourhood:
            parts.append(neighbourhood)

        city = (
            address.get("city")
            or address.get("town")
            or address.get("village")
            or address.get("municipality")
        )
        if city:
            parts.append(city)

        country = address.get("country")
        if country:
            parts.append(country)

        concise = ", ".join(parts) if parts else display

        return json.dumps({
            "concise_address": concise,
            "full_address": display,
            "structured": {
                "street": street,
                "house_number": house,
                "neighbourhood": neighbourhood,
                "city": city,
                "county": address.get("county"),
                "country": country,
            },
        }, ensure_ascii=False)

    except Exception as e:
        return f"Error during reverse geocoding: {str(e)}"
