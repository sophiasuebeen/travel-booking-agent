import json
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from app.models import FlightOption, TripParams
from app.tools.search_flights import hotel_nights, parse_flights, rank_flights, search_flights

NY = ZoneInfo("America/New_York")
SEOUL = ZoneInfo("Asia/Seoul")
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
MOVE_IN = datetime(2027, 1, 18, 10, 0, tzinfo=NY)
BUFFER_PLUS_JFK_RIDE = timedelta(minutes=90 + 50)


def trip(**overrides) -> TripParams:
    values = dict(
        date_from=date(2027, 1, 14),
        date_to=date(2027, 1, 18),
        move_in_at=MOVE_IN,
        school_address="70 Washington Square S, New York, NY",
    )
    return TripParams(**{**values, **overrides})


def flight(arrives_at: datetime, price: float, stops: int = 0, dest: str = "JFK", number="KE 1", layover_min=0):
    return FlightOption(
        airline="Korean Air",
        flight_number=number,
        origin="ICN",
        destination=dest,
        departs_at=(arrives_at - timedelta(hours=14)).astimezone(SEOUL),
        arrives_at=arrives_at,
        stops=stops,
        longest_layover_min=layover_min,
        price_usd=price,
    )


# --- parsing real SerpApi output ---


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


def test_parse_real_fixture_attaches_time_zones():
    flights = parse_flights(load("google_flights_ICN_JFK-EWR_2027-01-15.json"))
    # Two $632 itineraries share first and last legs but differ in the middle one.
    assert len(flights) == 11
    for f in flights:
        assert f.departs_at.tzinfo == SEOUL
        assert f.arrives_at.tzinfo == NY
        assert f.destination in {"JFK", "EWR"}
        assert f.booking_url and f.booking_url.startswith("https://www.google.com/travel/flights")


def test_parse_drops_exact_duplicates():
    raw = load("google_flights_ICN_JFK-EWR_2027-01-15.json")
    raw["other_flights"].append(raw["best_flights"][0])
    assert len(parse_flights(raw)) == 11


def test_parse_counts_stops_and_joins_flight_numbers():
    flights = parse_flights(load("google_flights_ICN_JFK-EWR_2027-01-16.json"))
    connecting = next(f for f in flights if f.flight_number == "AA 280 / AA 1819")
    assert connecting.stops == 1
    assert len(connecting.layovers) == 1 and connecting.layovers[0].startswith("DFW ")


def test_summary_shows_layovers_so_similar_itineraries_look_different():
    flights = parse_flights(load("google_flights_ICN_JFK-EWR_2027-01-15.json"))
    twins = [f for f in flights if f.price_usd == 632]
    assert len(twins) == 2
    assert twins[0].layovers == ["SFO 5h04m", "IAD 5h01m"]
    assert twins[1].layovers == ["SFO 2h05m", "IAD 8h01m"]


def test_parse_rejects_unknown_airport_time_zone():
    raw = {"best_flights": [{"price": 1, "flights": [{
        "airline": "X", "flight_number": "X 1",
        "departure_airport": {"id": "ZZZ", "time": "2027-01-15 10:00"},
        "arrival_airport": {"id": "JFK", "time": "2027-01-15 20:00"},
    }]}]}
    with pytest.raises(ValueError, match="ZZZ"):
        parse_flights(raw)


# --- hotel nights ---


@pytest.mark.parametrize(
    "arrival,nights",
    [
        (datetime(2027, 1, 16, 18, 0, tzinfo=NY), 2),
        (datetime(2027, 1, 17, 23, 30, tzinfo=NY), 1),
        (datetime(2027, 1, 18, 7, 0, tzinfo=NY), 0),  # move-in day arrival
        (datetime(2027, 1, 17, 2, 0, tzinfo=NY), 2),  # pre-dawn landing needs the night of the 16th
    ],
)
def test_hotel_nights(arrival, nights):
    assert hotel_nights(arrival, MOVE_IN) == nights


# --- ranking ---


def test_pricier_ticket_wins_when_it_saves_hotel_nights():
    early_cheap = flight(datetime(2027, 1, 15, 18, 0, tzinfo=NY), price=700, number="CHEAP")
    late_pricey = flight(datetime(2027, 1, 17, 18, 0, tzinfo=NY), price=900, number="LATE")
    top = rank_flights([early_cheap, late_pricey], trip())
    assert [r.flight.flight_number for r in top] == ["LATE", "CHEAP"]
    assert top[0].hotel_nights == 1 and top[1].hotel_nights == 3
    assert "$200 more than the cheapest fare but $200 less overall" in top[0].reason


def test_total_is_flight_plus_hotel_plus_ride_midpoint():
    r = rank_flights([flight(datetime(2027, 1, 16, 18, 0, tzinfo=NY), price=800)], trip())[0]
    assert r.total_usd == 800 + 2 * 200 + r.ride_mid_usd


def test_arrival_exactly_at_deadline_is_kept_and_one_minute_late_is_dropped():
    on_time = flight(MOVE_IN - BUFFER_PLUS_JFK_RIDE, price=800, number="ON_TIME")
    late = flight(MOVE_IN - BUFFER_PLUS_JFK_RIDE + timedelta(minutes=1), price=800, number="LATE")
    top = rank_flights([on_time, late], trip())
    assert [r.flight.flight_number for r in top] == ["ON_TIME"]


def test_direct_premium_can_flip_the_ranking():
    arrival = datetime(2027, 1, 16, 18, 0, tzinfo=NY)
    direct = flight(arrival, price=900, number="DIRECT")
    connecting = flight(arrival, price=800, stops=1, number="CONNECT")
    assert rank_flights([direct, connecting], trip())[0].flight.flight_number == "CONNECT"
    ranked = rank_flights([direct, connecting], trip(), direct_premium_usd=150)
    assert ranked[0].flight.flight_number == "DIRECT"


def test_hard_constraints():
    late_night = flight(datetime(2027, 1, 16, 23, 0, tzinfo=NY), price=500, number="NIGHT")
    connecting = flight(datetime(2027, 1, 16, 15, 0, tzinfo=NY), price=500, stops=1, number="CONNECT")
    ok = flight(datetime(2027, 1, 16, 15, 0, tzinfo=NY), price=900, number="OK")
    top = rank_flights([late_night, connecting, ok], trip(), direct_only=True, latest_arrival_hour=22)
    assert [r.flight.flight_number for r in top] == ["OK"]


def test_long_layovers_are_dropped_by_default_but_the_user_can_allow_them():
    arrival = datetime(2027, 1, 16, 18, 0, tzinfo=NY)
    short = flight(arrival, price=900, stops=1, number="SHORT", layover_min=6 * 60)
    long = flight(arrival, price=700, stops=1, number="LONG", layover_min=6 * 60 + 1)
    assert [r.flight.flight_number for r in rank_flights([short, long], trip())] == ["SHORT"]
    relaxed = rank_flights([short, long], trip(), max_layover_hours=None)
    assert [r.flight.flight_number for r in relaxed] == ["LONG", "SHORT"]


def test_departure_outside_date_range_is_dropped():
    f = flight(datetime(2027, 1, 17, 18, 0, tzinfo=NY), price=800)  # departs 1/17 18:00 in Seoul
    assert rank_flights([f], trip(date_from=date(2027, 1, 14), date_to=date(2027, 1, 16))) == []


def test_no_flights_returns_empty_list():
    assert rank_flights([], trip()) == []


def test_returns_at_most_three():
    flights = [
        flight(datetime(2027, 1, 16, 12 + i, 0, tzinfo=NY), price=800 + i, number=f"KE {i}")
        for i in range(5)
    ]
    assert len(rank_flights(flights, trip())) == 3


# --- end to end with fixtures ---


def test_search_flights_with_fixtures():
    top = search_flights(trip(date_from=date(2027, 1, 14), date_to=date(2027, 1, 16)))
    assert 1 <= len(top) <= 3
    assert [r.total_usd for r in top] == sorted(r.total_usd for r in top)
    for r in top:
        assert "\n" not in r.summary()


def test_search_flights_skips_days_without_data():
    calls = []

    def fake_fetch(origin, destinations, day):
        calls.append(day)
        return None

    assert search_flights(trip(), fetch=fake_fetch) == []
    assert len(calls) == 5  # 1/14 .. 1/18
