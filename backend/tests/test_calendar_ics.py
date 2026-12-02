"""Calendar export: event times, all-day hotel stay, iCalendar formatting."""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.calendar_ics import plan_events, to_ics
from app.models import ArrivalPlan, FlightOption, HotelOption, RideEstimate

NY = ZoneInfo("America/New_York")
CHI = ZoneInfo("America/Chicago")
SEOUL = ZoneInfo("Asia/Seoul")
NOW = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)


def make_plan(arrives_at: datetime, destination="JFK", hotel_nights=2) -> ArrivalPlan:
    flight = FlightOption(
        airline="Korean Air",
        flight_number="KE 81",
        origin="ICN",
        destination=destination,
        departs_at=datetime(2027, 1, 16, 10, 0, tzinfo=SEOUL),
        arrives_at=arrives_at,
        stops=0,
        price_usd=632,
        booking_url="https://example.com/flight",
    )
    hotel = (
        HotelOption(name="Washington Square Hotel, Inc", nightly_usd=200, nights=hotel_nights)
        if hotel_nights
        else None
    )
    ride = RideEstimate(
        from_airport=destination, vehicle="UberXL", low_usd=80, high_usd=100, duration_min=60,
        late_night=False, deeplink="https://m.uber.com/x",
    )
    return ArrivalPlan(flight=flight, hotel=hotel, ride=ride)


def test_events_follow_the_trip_in_order():
    plan = make_plan(datetime(2027, 1, 16, 11, 0, tzinfo=NY))
    move_in = datetime(2027, 1, 18, 10, 0, tzinfo=NY)
    events = plan_events(plan, move_in, buffer_min=90, school_address="70 Washington Square S")

    assert [e.key for e in events] == ["flight", "ride", "hotel", "move-in"]
    flight, ride, hotel, move = events
    assert flight.alarm_before == timedelta(hours=3)
    assert ride.start == datetime(2027, 1, 16, 12, 30, tzinfo=NY)  # landing + 90 min
    assert ride.end - ride.start == timedelta(minutes=60)
    assert (hotel.start, hotel.end) == (date(2027, 1, 16), date(2027, 1, 18))  # end is exclusive
    assert move.start == move_in and move.location == "70 Washington Square S"


def test_no_hotel_event_when_arriving_on_move_in_day():
    plan = make_plan(datetime(2027, 1, 18, 6, 0, tzinfo=NY), hotel_nights=0)
    events = plan_events(plan, datetime(2027, 1, 18, 10, 0, tzinfo=NY), 90, "campus")
    assert [e.key for e in events] == ["flight", "ride", "move-in"]
    assert "to campus" in events[1].title


def test_ics_uses_utc_across_airport_and_campus_zones():
    # Purdue: lands at O'Hare (Central), moves in on Eastern time.
    plan = make_plan(datetime(2027, 1, 16, 11, 0, tzinfo=CHI), destination="ORD")
    move_in = datetime(2027, 1, 18, 10, 0, tzinfo=NY)
    ics = to_ics(plan_events(plan, move_in, 90, "West Lafayette, IN"), "plan-1", NOW)

    assert "DTEND:20270116T170000Z" in ics  # 11:00 CST landing
    assert "DTSTART:20270118T150000Z" in ics  # 10:00 EST move-in
    assert "DTSTART;VALUE=DATE:20270116" in ics
    assert "UID:plan-1-move-in@arrival" in ics
    assert "TRIGGER:-PT3H" in ics and "TRIGGER:-P1D" in ics


def test_ics_escapes_text_and_folds_long_lines():
    plan = make_plan(datetime(2027, 1, 16, 11, 0, tzinfo=NY))
    ics = to_ics(plan_events(plan, datetime(2027, 1, 18, 10, 0, tzinfo=NY), 90, "a; b"), "p", NOW)

    assert ics.startswith("BEGIN:VCALENDAR\r\n") and ics.endswith("END:VCALENDAR\r\n")
    assert "Washington Square Hotel\\, Inc" in ics
    assert "LOCATION:a\\; b" in ics
    for line in ics.split("\r\n"):
        assert len(line.encode()) <= 75
    # Unfolding gives back the original text.
    assert "https://m.uber.com/x" in ics.replace("\r\n ", "")


def test_folding_never_splits_a_multibyte_character():
    plan = make_plan(datetime(2027, 1, 16, 11, 0, tzinfo=NY))
    ics = to_ics(plan_events(plan, datetime(2027, 1, 18, 10, 0, tzinfo=NY), 90, "기숙사 " * 30), "p", NOW)
    ics.encode().decode()  # would raise if a character were cut
    assert "기숙사 " * 30 in ics.replace("\r\n ", "").replace("\\n", "\n")
