"""estimate_ride: estimate an airport ride price range with a fare formula.

We don't call Uber's price API (it needs approval and forbids price
comparison). We apply a public-style fare formula to the trip distance and
time and return a range.

Distance and time come from a measured route when we have one (Manhattan),
otherwise from the straight-line distance with a road-detour factor and an
average speed. All fare numbers are rough assumptions to verify against
current published rates.
"""
from dataclasses import dataclass
from datetime import datetime
from math import asin, cos, radians, sin, sqrt
from urllib.parse import quote
from zoneinfo import ZoneInfo

from app.airports import AIRPORTS
from app.models import RideEstimate


@dataclass(frozen=True)
class Route:
    miles: float
    minutes: int
    fixed_fees_usd: float  # tolls + airport/congestion surcharges


# Measured routes, keyed by (airport, area). Better than the formula where we have them.
ROUTES: dict[tuple[str, str], Route] = {
    # airport fee + NYC congestion surcharge
    ("JFK", "manhattan"): Route(miles=17.0, minutes=50, fixed_fees_usd=2.50 + 2.75 + 1.50),
    # NJ -> NY tunnel toll + NYC congestion surcharge
    ("EWR", "manhattan"): Route(miles=16.0, minutes=45, fixed_fees_usd=17.00 + 2.75 + 1.50),
}

BASE_FARE_USD = 3.00
PER_MILE_USD = 1.80
PER_MINUTE_USD = 0.60
XL_MULTIPLIER = 1.6
XL_MIN_LARGE_SUITCASES = 3  # an UberX trunk fits about 2 large suitcases

SURGE_HEADROOM = 1.35  # high end of the range on a normal hour
LATE_NIGHT_SURGE_HEADROOM = 1.6
LATE_NIGHT_START_HOUR = 22
LATE_NIGHT_END_HOUR = 5

# Formula for routes we haven't measured: road distance = straight line x detour,
# average speed by trip length (short trips are mostly city streets, long ones highway).
CITY_DETOUR, HIGHWAY_DETOUR = 1.3, 1.2
SPEED_BY_ROAD_KM = [(15, 35), (40, 60)]  # (up to km, km/h)
HIGHWAY_KMH = 95
PICKUP_MINUTES = 15  # walking to the rideshare pickup zone, waiting
LONG_TRANSFER_KM = 80  # beyond this, a shuttle bus is usually the practical choice
KM_PER_MILE = 1.609


def _round_to_5(value: float) -> int:
    return int(5 * round(value / 5))


def _is_late_night(local: datetime) -> bool:
    return local.hour >= LATE_NIGHT_START_HOUR or local.hour < LATE_NIGHT_END_HOUR


def km_between(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))


def formula_route(airport_code: str, to: tuple[float, float]) -> Route:
    """Estimate road distance and time from the straight-line distance."""
    airport = AIRPORTS[airport_code]
    straight = km_between((airport.lat, airport.lng), to)
    road_km = straight * CITY_DETOUR
    kmh = next((speed for limit, speed in SPEED_BY_ROAD_KM if road_km <= limit), None)
    if kmh is None:
        road_km, kmh = straight * HIGHWAY_DETOUR, HIGHWAY_KMH
    minutes = round(PICKUP_MINUTES + road_km / kmh * 60)
    return Route(miles=round(road_km / KM_PER_MILE, 1), minutes=minutes, fixed_fees_usd=airport.pickup_fee_usd)


def uber_deeplink(to_address: str) -> str:
    return (
        "https://m.uber.com/ul/?action=setPickup&pickup=my_location"
        f"&dropoff[formatted_address]={quote(to_address)}"
    )


def estimate_ride(
    from_airport: str,
    to_address: str,
    depart_at: datetime,
    large_suitcases: int,
    *,
    to: tuple[float, float] | None = None,
    area: str | None = None,
) -> RideEstimate:
    """Estimate the ride from the airport to the student's address.

    Uses a measured route for (airport, area) when one exists, otherwise the
    distance formula to the `to` coordinates. depart_at must be timezone-aware;
    it's converted to the airport's local time to decide on late-night pricing.
    """
    code = from_airport.upper()
    if code not in AIRPORTS or code == "ICN":
        raise ValueError(f"unsupported airport: {from_airport}")
    route = ROUTES.get((code, area)) if area else None
    if route is None:
        if to is None:
            raise ValueError(f"no route from {code}: pass destination coordinates or a known area")
        route = formula_route(code, to)
    if depart_at.tzinfo is None or depart_at.utcoffset() is None:
        raise ValueError("depart_at must be timezone-aware")
    if large_suitcases < 0:
        raise ValueError("large_suitcases must be >= 0")

    vehicle = "UberXL" if large_suitcases >= XL_MIN_LARGE_SUITCASES else "UberX"
    distance_fare = BASE_FARE_USD + PER_MILE_USD * route.miles + PER_MINUTE_USD * route.minutes
    if vehicle == "UberXL":
        distance_fare *= XL_MULTIPLIER
    low = distance_fare + route.fixed_fees_usd

    late_night = _is_late_night(depart_at.astimezone(ZoneInfo(AIRPORTS[code].tz)))
    headroom = LATE_NIGHT_SURGE_HEADROOM if late_night else SURGE_HEADROOM
    high = distance_fare * headroom + route.fixed_fees_usd

    return RideEstimate(
        from_airport=code,
        vehicle=vehicle,
        low_usd=_round_to_5(low),
        high_usd=_round_to_5(high),
        duration_min=route.minutes,
        late_night=late_night,
        long_transfer=route.miles * KM_PER_MILE > LONG_TRANSFER_KM,
        destination=to_address,
        deeplink=uber_deeplink(to_address),
    )
