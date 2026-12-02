"""search_hotels: find hotels near school for the nights between arrival and move-in."""
from datetime import date
from math import asin, cos, radians, sin, sqrt
from typing import Callable

from app.models import HotelOption
from app.providers.serpapi import fetch_hotels

# v1 supports one school. (latitude, longitude)
SCHOOLS = {
    "NYU": (40.7308, -73.9973),  # Washington Square Park
}

WALK_KMH = 4.8
STREET_DETOUR = 1.25  # streets are longer than a straight line
MAX_CANDIDATES = 3

# Defaults for the open questions in the plan; the agent can override them.
DEFAULT_MAX_WALK_MINUTES = 30
DEFAULT_MIN_RATING = 3.5

HotelFetcher = Callable[[str, date, date], dict | None]


def _km_between(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))


def walk_minutes(a: tuple[float, float], b: tuple[float, float]) -> int:
    return round(_km_between(a, b) * STREET_DETOUR / WALK_KMH * 60)


def parse_hotels(raw: dict, nights: int, school: tuple[float, float]) -> list[HotelOption]:
    """Turn SerpApi Google Hotels results into HotelOptions. Hotels only, no vacation rentals."""
    options = []
    for item in raw.get("properties", []):
        if item.get("type") != "hotel":
            continue
        nightly = (item.get("rate_per_night") or {}).get("extracted_lowest")
        if nightly is None:
            continue  # sold out or no price shown
        gps = item.get("gps_coordinates")
        options.append(
            HotelOption(
                name=item["name"],
                nightly_usd=nightly,
                nights=nights,
                walk_minutes=walk_minutes(school, (gps["latitude"], gps["longitude"])) if gps else None,
                rating=item.get("overall_rating"),
                booking_url=item.get("link"),
            )
        )
    return options


def search_hotels(
    check_in: date,
    check_out: date,
    near: str = "NYU",
    *,
    max_nightly_usd: float | None = None,
    max_walk_minutes: int = DEFAULT_MAX_WALK_MINUTES,
    min_rating: float = DEFAULT_MIN_RATING,
    fetch: HotelFetcher = fetch_hotels,
) -> list[HotelOption]:
    """Return up to 3 of the cheapest hotels within walking distance of school.

    check_in is the arrival night, check_out is the move-in day. Arriving on
    move-in day means zero nights, so we return nothing without searching.
    """
    if near not in SCHOOLS:
        raise ValueError(f"unsupported school: {near}")
    nights = (check_out - check_in).days
    if nights < 0:
        raise ValueError("check_out must not be before check_in")
    if nights == 0:
        return []

    raw = fetch(near, check_in, check_out)
    if not raw:
        return []

    candidates = [
        h
        for h in parse_hotels(raw, nights, SCHOOLS[near])
        if h.walk_minutes is not None
        and h.walk_minutes <= max_walk_minutes
        and (h.rating or 0) >= min_rating
        and (max_nightly_usd is None or h.nightly_usd <= max_nightly_usd)
    ]
    candidates.sort(key=lambda h: (h.total_usd, h.walk_minutes))
    return candidates[:MAX_CANDIDATES]
