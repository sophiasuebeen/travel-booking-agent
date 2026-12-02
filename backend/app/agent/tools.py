"""Tools the agent calls. Thin wrappers that read/write session state and call the pure tools.

Each tool returns a small dict. Errors come back as {"status": "error", "message": ...}
so the model can ask the user to fix the input instead of crashing.
"""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from google.adk.tools import ToolContext

from app.agent import state as S
from app.agent.persistence import save_plan, save_trip
from app.airlines import canonical
from app.models import ArrivalPlan, HotelOption, RankedFlight, RideEstimate, TripParams
from app.providers.serpapi import available_flight_dates, offline_only
from app.schools import get_school
from app.trip_dates import MAX_RANGE_DAYS, complete_range
from app.tools.estimate_ride import estimate_ride, uber_deeplink
from app.tools.plan import booking_links, check_in_date, itinerary, typical_nightly_rate
from app.tools.search_flights import DEFAULT_NIGHTLY_HOTEL_USD, search_flight_options
from app.tools.search_hotels import search_hotels

SEOUL = ZoneInfo("Asia/Seoul")


def _today() -> date:
    return datetime.now(SEOUL).date()


def _error(message: str) -> dict:
    return {"status": "error", "message": message}


def _trip(tool_context: ToolContext) -> TripParams | None:
    raw = tool_context.state.get(S.TRIP)
    return TripParams.model_validate(raw) if raw else None


def _clear_selection(tool_context: ToolContext) -> None:
    # Assign through ADK's State wrapper so the invalidation is persisted.
    for key in (S.SELECTED_FLIGHT, S.HOTEL_OPTIONS, S.RIDE, S.PLAN, S.PLAN_ID):
        tool_context.state[key] = None


def set_trip_details(
    move_in_date: str,
    move_in_time: str,
    large_suitcases: int,
    tool_context: ToolContext,
    school: str = "NYU",
    date_from: str = "",
    date_to: str = "",
    preferred_airlines: list[str] | None = None,
    direct_premium_usd: float = 0.0,
) -> dict:
    """Save the student's trip details. Call this once you know all of them.

    Args:
        move_in_date: Dorm move-in date, YYYY-MM-DD.
        move_in_time: Earliest move-in time in the campus time zone, HH:MM (24h).
        large_suitcases: Number of large checked suitcases.
        school: School name or code as the user said it (e.g. "NYU", "컬럼비아", "UC Berkeley").
        date_from: Earliest departure date from Seoul (ICN), YYYY-MM-DD. Leave empty unless the user
            asked for specific dates; the default is the 7 days up to move-in.
        date_to: Latest departure date from Seoul (ICN), YYYY-MM-DD. Leave empty unless the user asked.
            At most 6 days after date_from (7 departure days counting both ends).
        preferred_airlines: Airlines the student prefers even if pricier, as they said them
            (e.g. ["대한항공", "Air Premia"]). Empty if no preference.
        direct_premium_usd: How many extra dollars the student would pay in total to fly nonstop. 0 if none.
    """
    try:
        sch = get_school(school)
        move_day = date.fromisoformat(move_in_date)
        move_in_at = datetime.combine(move_day, time.fromisoformat(move_in_time), ZoneInfo(sch.tz))
        given_from = date.fromisoformat(date_from) if date_from else None
        given_to = date.fromisoformat(date_to) if date_to else None
    except ValueError as e:
        return _error(str(e))
    start, end = complete_range(move_day, _today(), given_from, given_to)
    defaulted = given_from is None and given_to is None
    if start < _today():
        return _error(f"date_from {start} is in the past (today is {_today()}); ask the user for future dates")
    if end < start:
        return _error("date_to is before date_from")
    if (end - start).days >= MAX_RANGE_DAYS:
        days = (end - start).days + 1
        latest_week = end - timedelta(days=MAX_RANGE_DAYS - 1)
        return _error(
            f"{start}..{end} is {days} departure days; the range can cover at most {MAX_RANGE_DAYS} days "
            f"counting both ends. Suggest {latest_week}..{end} (the {MAX_RANGE_DAYS} days closest to move-in)."
        )
    if start > move_day:
        return _error("the earliest departure is after move-in")
    if large_suitcases < 0:
        return _error("large_suitcases must be 0 or more")
    if direct_premium_usd < 0:
        return _error("direct_premium_usd must be 0 or more")

    trip = TripParams(
        date_from=start,
        date_to=end,
        move_in_at=move_in_at,
        school=sch.key,
        destinations=list(sch.airports),
        school_address=sch.address,
        large_suitcases=large_suitcases,
    )
    known = [c for c in (canonical(a) for a in preferred_airlines or []) if c]
    unknown = [a for a in preferred_airlines or [] if canonical(a) is None]
    _clear_selection(tool_context)
    tool_context.state[S.FLIGHT_OPTIONS] = []
    tool_context.state[S.TRIP] = {
        **trip.model_dump(mode="json"),
        "school": sch.key,
        "preferred_airlines": list(dict.fromkeys(known)),
        "direct_premium_usd": direct_premium_usd,
    }
    tool_context.state[S.STAGE] = "choosing_flight"
    save_trip(tool_context.session.id, sch.key, trip)
    result = {
        "status": "ok",
        "saved": f"{sch.key}, depart {start}..{end}, move-in {move_in_at:%Y-%m-%d %H:%M}",
        "departure_range": f"{start}..{end}",
        "preferred_airlines": known,
        "direct_premium_usd": direct_premium_usd,
    }
    if defaulted:
        result["note"] = (
            f"Departure range defaulted to {start}..{end} (up to {MAX_RANGE_DAYS} days ending on move-in day). "
            "Tell the user and say they can change it."
        )
    if unknown:
        result["unrecognized_airlines"] = unknown
    return result


def find_flights(
    tool_context: ToolContext,
    direct_only: bool = False,
    max_layover_hours: float = 6.0,
    latest_arrival_hour: int = 24,
    direct_premium_usd: float = -1,
) -> dict:
    """Find up to 3 flights ranked by total arrival cost (flight + hotel nights + ride).

    Args:
        direct_only: Only nonstop flights.
        max_layover_hours: Longest acceptable single layover. Default 6.
        latest_arrival_hour: Drop flights landing at or after this campus-local hour (0-24). 24 = no limit.
        direct_premium_usd: Override the nonstop premium saved with the trip. -1 = use the saved value.
    """
    trip = _trip(tool_context)
    if trip is None:
        return _error("trip details are missing; call set_trip_details first")
    school = tool_context.state[S.TRIP]["school"]

    _clear_selection(tool_context)
    tool_context.state[S.FLIGHT_OPTIONS] = []
    tool_context.state[S.STAGE] = "choosing_flight"

    # Price hotel nights with a real local rate: one search for the night before move-in.
    move_day = trip.move_in_at.date()
    eve_hotels = search_hotels(move_day - timedelta(days=1), move_day, school)
    nightly = typical_nightly_rate(eve_hotels, DEFAULT_NIGHTLY_HOTEL_USD)

    ranked, preferred = search_flight_options(
        trip,
        preferred_airlines=tool_context.state[S.TRIP].get("preferred_airlines"),
        nightly_hotel_usd=nightly,
        direct_only=direct_only,
        max_layover_hours=max_layover_hours,
        latest_arrival_hour=None if latest_arrival_hour >= 24 else latest_arrival_hour,
        direct_premium_usd=(
            direct_premium_usd
            if direct_premium_usd >= 0
            else tool_context.state[S.TRIP].get("direct_premium_usd", 0.0)
        ),
    )
    # One numbered list: top picks first, then preferred-airline picks.
    tool_context.state[S.FLIGHT_OPTIONS] = [r.model_dump(mode="json") for r in ranked + preferred]
    if not ranked and offline_only():
        saved = available_flight_dates()
        in_range = [d for d in saved if trip.date_from <= d <= trip.date_to]
        if not in_range:
            return {
                "status": "no_data",
                "message": (
                    "Offline mode: real flight search is turned off (USE_FIXTURES=1) and there is no saved "
                    "data for these dates. "
                    f"Saved dates: {', '.join(map(str, saved)) or 'none'}. Tell the user this is a data limit, "
                    "not a lack of flights."
                ),
            }
    if not ranked:
        return {
            "status": "no_results",
            "message": "No flight makes move-in with these filters. Suggest widening dates or relaxing filters.",
        }
    result = {
        "status": "ok",
        "hotel_nightly_estimate_usd": nightly,
        "options": [f"{i}. {r.summary()}" for i, r in enumerate(ranked, start=1)],
    }
    if preferred:
        start = len(ranked) + 1
        result["preferred_airline_options"] = [f"{i}. {r.summary()}" for i, r in enumerate(preferred, start=start)]
    return result


def choose_flight(option_number: int, tool_context: ToolContext) -> dict:
    """Pick one of the flights from find_flights, then get hotel options and the ride estimate.

    Args:
        option_number: The number shown next to the flight (1-6).
    """
    trip = _trip(tool_context)
    options = tool_context.state.get(S.FLIGHT_OPTIONS) or []
    if trip is None or not options:
        return _error("no flight options yet; call find_flights first")
    if not 1 <= option_number <= len(options):
        return _error(f"option_number must be between 1 and {len(options)}")

    chosen = RankedFlight.model_validate(options[option_number - 1])
    f = chosen.flight
    school = tool_context.state[S.TRIP]["school"]
    hotels = search_hotels(check_in_date(f.arrives_at, trip.move_in_at), trip.move_in_at.date(), school)
    sch = get_school(school)
    ride = estimate_ride(
        f.destination,
        trip.school_address,
        f.arrives_at + timedelta(minutes=trip.buffer_min),
        trip.large_suitcases,
        to=(sch.lat, sch.lng),
        area=sch.ride_area,
    )

    _clear_selection(tool_context)
    tool_context.state[S.SELECTED_FLIGHT] = chosen.model_dump(mode="json")
    tool_context.state[S.HOTEL_OPTIONS] = [h.model_dump(mode="json") for h in hotels]
    tool_context.state[S.RIDE] = ride.model_dump(mode="json")
    tool_context.state[S.STAGE] = "choosing_hotel"
    return {
        "status": "ok",
        "hotel_nights": chosen.hotel_nights,
        "hotels": [f"{i}. {h.summary()}" for i, h in enumerate(hotels, start=1)]
        or ["No hotel needed (arriving on move-in day)" if chosen.hotel_nights == 0 else "No hotels found"],
        "ride": ride.summary(),
    }


def confirm_plan(hotel_option_number: int, tool_context: ToolContext) -> dict:
    """Build the final arrival plan with the chosen hotel.

    Args:
        hotel_option_number: The number shown next to the hotel (1-3), or 0 when no hotel is needed.
    """
    trip = _trip(tool_context)
    selected = tool_context.state.get(S.SELECTED_FLIGHT)
    if trip is None or selected is None:
        return _error("no flight chosen yet; call choose_flight first")
    hotels = tool_context.state.get(S.HOTEL_OPTIONS) or []
    if hotel_option_number == 0:
        if RankedFlight.model_validate(selected).hotel_nights > 0:
            return _error("a hotel is required before move-in; choose a hotel or a different flight")
        hotel = None
    elif 1 <= hotel_option_number <= len(hotels):
        hotel = HotelOption.model_validate(hotels[hotel_option_number - 1])
    else:
        return _error(f"hotel_option_number must be 0..{len(hotels)}")

    ride = RideEstimate.model_validate(tool_context.state[S.RIDE])
    if hotel:
        # Hotels are near campus; keep the area's fare estimate and localize the dropoff.
        locality = get_school(trip.school).address.partition(",")[2].strip()
        dropoff = f"{hotel.name}, {locality}"
        ride = ride.model_copy(update={"destination": dropoff, "deeplink": uber_deeplink(dropoff)})
    plan = ArrivalPlan(flight=RankedFlight.model_validate(selected).flight, hotel=hotel, ride=ride)
    plan_id = save_plan(tool_context.session.id, plan)
    tool_context.state[S.PLAN] = plan.model_dump(mode="json")
    tool_context.state[S.PLAN_ID] = str(plan_id) if plan_id else None
    tool_context.state[S.STAGE] = "done"
    return {
        "status": "ok",
        "saved": plan_id is not None,
        "itinerary": itinerary(plan, trip.move_in_at, trip.buffer_min),
        "booking_links": booking_links(plan),
    }
