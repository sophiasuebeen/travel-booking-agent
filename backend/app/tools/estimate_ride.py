"""estimate_ride: estimate an airport ride price range with a fare formula.

We don't call Uber's price API (it needs approval and forbids price
comparison). Instead we apply a public-style fare formula to a fixed
distance/time table and return a range.

All fare numbers below are rough assumptions for NYC and should be checked
against current published rates before relying on them.
"""
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

from app.models import RideEstimate


@dataclass(frozen=True)
class Route:
    miles: float
    minutes: int
    tz: str
    fixed_fees_usd: float  # tolls + airport/congestion surcharges


# v1: one destination area (lower Manhattan, around NYU), so the table is per airport.
ROUTES: dict[str, Route] = {
    # airport fee + NYC congestion surcharge
    "JFK": Route(miles=17.0, minutes=50, tz="America/New_York", fixed_fees_usd=2.50 + 2.75 + 1.50),
    # NJ -> NY tunnel toll + NYC congestion surcharge
    "EWR": Route(miles=16.0, minutes=45, tz="America/New_York", fixed_fees_usd=17.00 + 2.75 + 1.50),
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


def _round_to_5(value: float) -> int:
    return int(5 * round(value / 5))


def _is_late_night(local: datetime) -> bool:
    return local.hour >= LATE_NIGHT_START_HOUR or local.hour < LATE_NIGHT_END_HOUR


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
) -> RideEstimate:
    """Estimate the ride from the airport to the student's address.

    depart_at must be timezone-aware; it's converted to the airport's local
    time to decide whether late-night pricing applies.
    """
    route = ROUTES.get(from_airport.upper())
    if route is None:
        raise ValueError(f"unsupported airport: {from_airport}")
    if depart_at.tzinfo is None or depart_at.utcoffset() is None:
        raise ValueError("depart_at must be timezone-aware")
    if large_suitcases < 0:
        raise ValueError("large_suitcases must be >= 0")

    vehicle = "UberXL" if large_suitcases >= XL_MIN_LARGE_SUITCASES else "UberX"
    distance_fare = BASE_FARE_USD + PER_MILE_USD * route.miles + PER_MINUTE_USD * route.minutes
    if vehicle == "UberXL":
        distance_fare *= XL_MULTIPLIER
    low = distance_fare + route.fixed_fees_usd

    late_night = _is_late_night(depart_at.astimezone(ZoneInfo(route.tz)))
    headroom = LATE_NIGHT_SURGE_HEADROOM if late_night else SURGE_HEADROOM
    high = distance_fare * headroom + route.fixed_fees_usd

    return RideEstimate(
        from_airport=from_airport.upper(),
        vehicle=vehicle,
        low_usd=_round_to_5(low),
        high_usd=_round_to_5(high),
        duration_min=route.minutes,
        late_night=late_night,
        destination=to_address,
        deeplink=uber_deeplink(to_address),
    )
