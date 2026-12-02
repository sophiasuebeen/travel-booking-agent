"""Build the arrival itinerary and cost breakdown. Pure functions, no LLM."""
from datetime import date, datetime, timedelta
from statistics import median

from app.models import ArrivalPlan, HotelOption
from app.tools.search_flights import hotel_nights


def check_in_date(arrives_at: datetime, move_in_at: datetime) -> date:
    """Hotel check-in date: move-in day minus the nights we need (handles pre-dawn landings)."""
    return move_in_at.date() - timedelta(days=hotel_nights(arrives_at, move_in_at))


def typical_nightly_rate(hotels: list[HotelOption], fallback: float) -> float:
    """Median nightly rate of the given hotels, used to rank flights before the real hotel search."""
    if not hotels:
        return fallback
    return round(median(h.nightly_usd for h in hotels), 2)


def itinerary(plan: ArrivalPlan, move_in_at: datetime, buffer_min: int) -> list[str]:
    """Timeline lines, ending with the cost breakdown.

    Airport times are in the airport's local time and campus times in the
    campus time zone; they differ for e.g. Purdue (lands in Chicago).
    """
    campus_tz = move_in_at.tzinfo
    f, ride, hotel = plan.flight, plan.ride, plan.hotel
    land = f.arrives_at  # already in the arrival airport's local time
    leave = land + timedelta(minutes=buffer_min)
    arrive_city = (leave + timedelta(minutes=ride.duration_min)).astimezone(campus_tz)

    lines = [
        f"{land:%a %m/%d %H:%M} Land at {f.destination} ({f.airline} {f.flight_number})",
        f"{leave:%a %m/%d %H:%M} Leave the airport after immigration and bags ({buffer_min} min buffer)",
    ]
    if hotel:
        lines.append(
            f"{arrive_city:%a %m/%d %H:%M} Arrive at {hotel.name} by {ride.vehicle} "
            f"(about ${ride.low_usd}-{ride.high_usd})"
        )
        lines.append(f"Stay {hotel.nights} night(s) at {hotel.name}")
    else:
        lines.append(
            f"{arrive_city:%a %m/%d %H:%M} Arrive at school by {ride.vehicle} "
            f"(about ${ride.low_usd}-{ride.high_usd})"
        )
    lines.append(f"{move_in_at:%a %m/%d %H:%M} Move in")

    hotel_cost = hotel.total_usd if hotel else 0
    lines.append(
        f"Total about ${plan.total_usd:,.0f} = flight ${f.price_usd:,.0f} + hotel ${hotel_cost:,.0f} "
        f"+ ride ~${ride.mid_usd:,.0f}"
    )
    return lines


def booking_links(plan: ArrivalPlan) -> dict[str, str]:
    """Where the user goes to book. We hand off; we don't book."""
    links = {"ride": plan.ride.deeplink}
    if plan.flight.booking_url:
        links["flight"] = plan.flight.booking_url
    if plan.hotel and plan.hotel.booking_url:
        links["hotel"] = plan.hotel.booking_url
    return links
