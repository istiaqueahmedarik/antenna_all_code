from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class LatLonAlt:
    lat: float
    lon: float
    alt_m: float = 0.0


def is_valid_lat_lon(lat: float, lon: float) -> bool:
    return -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0


def bearing_degrees(from_lat: float, from_lon: float, to_lat: float, to_lon: float) -> float:
    """Initial bearing from (from_lat,from_lon) to (to_lat,to_lon), in degrees [0, 360)."""
    if not (is_valid_lat_lon(from_lat, from_lon) and is_valid_lat_lon(to_lat, to_lon)):
        raise ValueError("Invalid latitude/longitude")

    lat1 = math.radians(from_lat)
    lat2 = math.radians(to_lat)
    dlon = math.radians(to_lon - from_lon)

    y = math.sin(dlon) * math.cos(lat2)
    x = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)

    if x == 0.0 and y == 0.0:
        return 0.0

    brng = math.degrees(math.atan2(y, x))
    return (brng + 360.0) % 360.0
