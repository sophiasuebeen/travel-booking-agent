"""search_flights: fetch, normalize, filter and rank flights by total arrival cost.

The ranking is the core idea of the app: a pricier ticket can win if it
saves hotel nights before move-in.
"""
from datetime import date, datetime, timedelta
from typing import Callable
from zoneinfo import ZoneInfo

from app.airlines import operated_by
from app.airports import AIRPORT_TZ
from app.models import FlightOption, RankedFlight, TripParams
from app.providers.serpapi import fetch_flights
from app.schools import get_school
from app.tools.estimate_ride import estimate_ride


# Before the hotel search we don't know real prices, so we assume a nightly
# rate near school. Assumption; replace with hotel search results later.
DEFAULT_NIGHTLY_HOTEL_USD = 200.0
# Arriving before this hour means you need a bed for the previous night.
EARLY_MORNING_HOUR = 5
MAX_CANDIDATES = 3
MAX_PREFERRED = 3  # one per preferred airline, shown after the top picks
# Default cap on a single layover. The agent can ask the user and change it.
DEFAULT_MAX_LAYOVER_HOURS = 6.0

Fetcher = Callable[[str, list[str], date], dict | None]


def _local(airport: dict) -> datetime:
    """SerpApi gives naive local times like '2027-01-15 18:50'. Attach the airport's zone."""
    tz = AIRPORT_TZ.get(airport["id"])
    if tz is None:
        raise ValueError(f"unknown airport time zone: {airport['id']}")
    return datetime.strptime(airport["time"], "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo(tz))


def _layover(layover: dict) -> str:
    hours, minutes = divmod(layover.get("duration", 0), 60)
    return f"{layover['id']} {hours}h{minutes:02d}m"


def parse_flights(raw: dict) -> list[FlightOption]:
    """Turn one SerpApi Google Flights response into FlightOptions, without duplicates."""
    link = raw.get("search_metadata", {}).get("google_flights_url")
    options: dict[tuple, FlightOption] = {}
    for group in ("best_flights", "other_flights"):
        for item in raw.get(group, []):
            legs = item.get("flights") or []
            if not legs or "price" not in item:
                continue
            first, last = legs[0], legs[-1]
            option = FlightOption(
                airline=first["airline"],
                flight_number=" / ".join(leg["flight_number"] for leg in legs),
                origin=first["departure_airport"]["id"],
                destination=last["arrival_airport"]["id"],
                departs_at=_local(first["departure_airport"]),
                arrives_at=_local(last["arrival_airport"]),
                stops=len(legs) - 1,
                layovers=[_layover(l) for l in item.get("layovers", [])],
                longest_layover_min=max((l.get("duration", 0) for l in item.get("layovers", [])), default=0),
                price_usd=item["price"],
                booking_url=link,
            )
            key = (option.flight_number, option.departs_at, option.price_usd)
            options.setdefault(key, option)
    return list(options.values())


def hotel_nights(arrives_at: datetime, move_in_at: datetime) -> int:
    """Nights between landing and move-in. A pre-dawn landing needs the previous night too."""
    arrival_day = arrives_at.astimezone(move_in_at.tzinfo).date()
    if arrives_at.astimezone(move_in_at.tzinfo).hour < EARLY_MORNING_HOUR:
        arrival_day -= timedelta(days=1)
    return max(0, (move_in_at.date() - arrival_day).days)


def rank_all(
    flights: list[FlightOption],
    trip: TripParams,
    *,
    nightly_hotel_usd: float = DEFAULT_NIGHTLY_HOTEL_USD,
    direct_premium_usd: float = 0.0,
    direct_only: bool = False,
    latest_arrival_hour: int | None = None,
    max_layover_hours: float | None = DEFAULT_MAX_LAYOVER_HOURS,
) -> list[RankedFlight]:
    """Every flight that makes move-in, sorted by total cost (flight + hotel + ride)."""
    school = get_school(trip.school)
    ranked: list[RankedFlight] = []
    for f in flights:
        if f.destination not in trip.destinations:
            continue
        if direct_only and not f.is_direct:
            continue
        if max_layover_hours is not None and f.longest_layover_min > max_layover_hours * 60:
            continue
        if not trip.date_from <= f.departs_at.date() <= trip.date_to:
            continue  # the date range is about departure, in the origin's local time
        local_arrival = f.arrives_at.astimezone(trip.move_in_at.tzinfo)
        if latest_arrival_hour is not None and local_arrival.hour >= latest_arrival_hour:
            continue

        leave_airport_at = f.arrives_at + timedelta(minutes=trip.buffer_min)
        ride = estimate_ride(
            f.destination,
            trip.school_address,
            leave_airport_at,
            trip.large_suitcases,
            to=(school.lat, school.lng),
            area=school.ride_area,
        )
        if leave_airport_at + timedelta(minutes=ride.duration_min) > trip.move_in_at:
            continue  # misses move-in

        nights = hotel_nights(f.arrives_at, trip.move_in_at)
        premium = 0 if f.is_direct else direct_premium_usd
        hotel = nights * nightly_hotel_usd
        total = f.price_usd + hotel + ride.mid_usd
        ranked.append(
            RankedFlight(
                flight=f,
                effective_flight_usd=f.price_usd + premium,
                hotel_nights=nights,
                hotel_usd=hotel,
                ride_mid_usd=ride.mid_usd,
                total_usd=total,
                score_usd=total + premium,
            )
        )

    ranked.sort(key=lambda r: (r.score_usd, r.flight.arrives_at - r.flight.departs_at))
    return ranked


def rank_flights(flights: list[FlightOption], trip: TripParams, **filters) -> list[RankedFlight]:
    """Top 3 by total cost (plus the nonstop premium), each with a one-line reason."""
    ranked = rank_all(flights, trip, **filters)
    top = ranked[:MAX_CANDIDATES]
    _add_reasons(top, ranked, filters.get("direct_premium_usd", 0.0))
    return top


def preferred_picks(
    ranked: list[RankedFlight], top: list[RankedFlight], preferred: list[str]
) -> list[RankedFlight]:
    """Best flight of each preferred airline that isn't already in the top picks, cheapest first.

    Students often pay more to fly a Korean airline; we show that option and
    what it costs compared with option 1, instead of hiding it.
    """
    picks: list[RankedFlight] = []
    for r in top:
        if operated_by(r.flight, preferred):
            r.reason = f"{r.reason} Preferred airline.".strip()
            r.reason_ko = " · ".join(filter(None, [r.reason_ko, "선호 항공사"]))
    for airline in preferred:
        if any(operated_by(r.flight, [airline]) for r in top):
            continue  # already visible
        best = next((r for r in ranked if operated_by(r.flight, [airline]) and r not in picks), None)
        if best is None:
            continue
        diff = best.total_usd - top[0].total_usd
        notes = [f"Preferred airline; ${diff:.0f} more in total than option 1"]
        notes_ko = [f"선호 항공사 · 1번보다 총 ${diff:.0f} 더"]
        if best.flight.is_direct:
            notes.append("direct")
            notes_ko.append("직항")
        best.reason = "; ".join(notes) + "."
        best.reason_ko = " · ".join(notes_ko)
        picks.append(best)
    picks.sort(key=lambda r: r.total_usd)
    return picks[:MAX_PREFERRED]


def collect_flights(trip: TripParams, fetch: Fetcher = fetch_flights) -> list[FlightOption]:
    """Fetch and parse every day in the trip's departure range."""
    flights: list[FlightOption] = []
    day = trip.date_from
    while day <= trip.date_to:
        for origin in trip.origins:
            raw = fetch(origin, trip.destinations, day)
            if raw:
                flights.extend(parse_flights(raw))
        day += timedelta(days=1)
    return flights


def search_flight_options(
    trip: TripParams,
    *,
    fetch: Fetcher = fetch_flights,
    preferred_airlines: list[str] | None = None,
    **filters,
) -> tuple[list[RankedFlight], list[RankedFlight]]:
    """(top picks by total cost, best options on the student's preferred airlines)."""
    ranked = rank_all(collect_flights(trip, fetch), trip, **filters)
    top = ranked[:MAX_CANDIDATES]
    _add_reasons(top, ranked, filters.get("direct_premium_usd", 0.0))
    preferred = preferred_picks(ranked, top, preferred_airlines) if preferred_airlines and top else []
    return top, preferred


def _add_reasons(top: list[RankedFlight], all_ranked: list[RankedFlight], direct_premium_usd: float = 0.0) -> None:
    """Explain each pick against the cheapest ticket, so the model doesn't do the math."""
    if not top:
        return
    cheapest_ticket = min(all_ranked, key=lambda r: r.flight.price_usd)
    cheapest_total = min(all_ranked, key=lambda r: r.total_usd)
    for i, r in enumerate(top):
        notes, notes_ko = [], []
        if i == 0:
            if r is cheapest_total or r.total_usd <= cheapest_total.total_usd:
                notes.append("lowest total cost")
                notes_ko.append("총비용이 가장 낮아요")
            elif r.flight.is_direct and direct_premium_usd > 0:
                extra = r.total_usd - cheapest_total.total_usd
                notes.append(
                    f"nonstop; ${extra:.0f} more than the cheapest option, within the ${direct_premium_usd:.0f} "
                    "you'd pay for nonstop"
                )
                notes_ko.append(f"직항 · 가장 싼 옵션보다 ${extra:.0f} 비싸지만 직항 예산 ${direct_premium_usd:.0f} 안")
        if r is not cheapest_ticket:
            ticket_diff = r.flight.price_usd - cheapest_ticket.flight.price_usd
            total_diff = cheapest_ticket.total_usd - r.total_usd
            if ticket_diff > 0 and total_diff > 0:
                # Say where the saving comes from: fewer hotel nights, a cheaper airport ride, or both.
                why, why_ko = _savings_breakdown(cheapest_ticket, r)
                notes.append(
                    f"ticket ${ticket_diff:.0f} more than the cheapest fare but ${total_diff:.0f} less overall"
                    + (f" ({why})" if why else "")
                )
                notes_ko.append(
                    f"최저가 항공권보다 ${ticket_diff:.0f} 비싸지만 "
                    + (f"{why_ko}로 " if why_ko else "")
                    + f"총 ${total_diff:.0f} 절약"
                )
        if r.flight.is_direct and not any(n.startswith("nonstop") for n in notes):
            notes.append("direct")
            notes_ko.append("직항")
        text = "; ".join(notes)
        r.reason = f"{text[0].upper()}{text[1:]}." if text else ""
        r.reason_ko = " · ".join(notes_ko)


MIN_RIDE_SAVING_USD = 10  # smaller differences are noise in a range estimate


def _savings_breakdown(cheapest: RankedFlight, r: RankedFlight) -> tuple[str, str]:
    """Which costs are lower than with the cheapest ticket, in English and Korean."""
    en, ko = [], []
    fewer_nights = cheapest.hotel_nights - r.hotel_nights
    if fewer_nights > 0:
        en.append(f"{fewer_nights} fewer hotel night(s)")
        ko.append(f"호텔 {fewer_nights}박 감소")
    ride_saving = cheapest.ride_mid_usd - r.ride_mid_usd
    if ride_saving >= MIN_RIDE_SAVING_USD:
        en.append(f"${ride_saving:.0f} cheaper airport ride")
        ko.append(f"공항 이동비 ${ride_saving:.0f} 감소")
    return ", ".join(en), "·".join(ko)


def search_flights(trip: TripParams, *, fetch: Fetcher = fetch_flights, **filters) -> list[RankedFlight]:
    """Search every day in the trip's range and return up to 3 ranked candidates."""
    return rank_flights(collect_flights(trip, fetch), trip, **filters)
