"""Geospatial helpers: coordinate validation, Haversine distance, and ZIP/city lookup."""

from __future__ import annotations

import math
from typing import Dict, Optional, Tuple

EARTH_RADIUS_MILES = 3958.7613

# Built-in offline lookup for common NC & US cities/ZIP codes (can be extended with a full ZIP CSV)
KNOWN_LOCATIONS: Dict[str, Tuple[float, float]] = {
    "27514": (35.9132, -79.0558),  # Chapel Hill, NC
    "chapel hill": (35.9132, -79.0558),
    "27701": (35.9940, -78.8986),  # Durham, NC
    "durham": (35.9940, -78.8986),
    "27601": (35.7796, -78.6382),  # Raleigh, NC
    "raleigh": (35.7796, -78.6382),
    "27511": (35.7915, -78.7811),  # Cary, NC
    "cary": (35.7915, -78.7811),
    "28202": (35.2271, -80.8431),  # Charlotte, NC
    "charlotte": (35.2271, -80.8431),
    "28801": (35.5951, -82.5515),  # Asheville, NC
    "asheville": (35.5951, -82.5515),
    "28401": (34.2257, -77.9447),  # Wilmington, NC
    "wilmington": (34.2257, -77.9447),
    "27401": (36.0726, -79.7920),  # Greensboro, NC
    "greensboro": (36.0726, -79.7920),
    "10027": (40.8075, -73.9626),  # New York (Columbia)
    "new york": (40.7128, -74.0060),
    "02138": (42.3770, -71.1167),  # Cambridge, MA
    "boston": (42.3601, -71.0589),
    "19104": (39.9522, -75.1932),  # Philadelphia, PA
    "94305": (37.4275, -122.1697),  # Stanford, CA
    "46556": (41.7056, -86.2353),  # Notre Dame, IN
}


def parse_coordinate(value: object) -> Optional[float]:
    """Safely parse a raw CSV value into a finite float, or return None."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        num = float(text)
    except ValueError:
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    return num


def is_valid_lat_lon(lat: Optional[float], lon: Optional[float]) -> bool:
    """Return True if latitude is in [-90, 90] and longitude is in [-180, 180]."""
    if lat is None or lon is None:
        return False
    return -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in statute miles between two WGS84 points."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_MILES * c


def resolve_location(query: str) -> Optional[Tuple[float, float]]:
    """Resolve a ZIP code or city name from the built-in lookup table."""
    key = query.strip().lower()
    return KNOWN_LOCATIONS.get(key)
