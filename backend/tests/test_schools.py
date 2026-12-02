from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.airports import AIRPORTS
from app.models import FlightOption, TripParams
from app.schools import SCHOOLS, get_school
from app.tools.estimate_ride import estimate_ride
from app.tools.search_flights import rank_all


@pytest.mark.parametrize(
    "said,key",
    [("컬럼비아", "COLUMBIA"), ("UC Berkeley", "BERKELEY"), ("버클리", "BERKELEY"), ("harvard university", "HARVARD"),
     ("Purdue", "PURDUE"), ("nyu", "NYU")],
)
def test_school_aliases(said, key):
    assert get_school(said).key == key


def test_every_school_has_known_airports_in_the_same_region():
    for s in SCHOOLS.values():
        for code in s.airports:
            airport = AIRPORTS[code]
            assert abs(airport.lat - s.lat) < 3 and abs(airport.lng - s.lng) < 3, (s.key, code)
        ZoneInfo(s.tz)  # valid zone name


def test_purdue_deadline_uses_campus_time_not_chicago_time():
    """O'Hare is on Central time, Purdue on Eastern: landing 07:00 CT is 08:00 on campus."""
    purdue = SCHOOLS["PURDUE"]
    eastern, central = ZoneInfo(purdue.tz), ZoneInfo(AIRPORTS["ORD"].tz)
    land = datetime(2027, 1, 5, 7, 0, tzinfo=central)
    ride = estimate_ride("ORD", purdue.address, land + timedelta(minutes=90), 2, to=(purdue.lat, purdue.lng))
    ready_on_campus = (land + timedelta(minutes=90 + ride.duration_min)).astimezone(eastern)

    def trip(move_in_at):
        return TripParams(
            date_from=date(2027, 1, 4), date_to=date(2027, 1, 5), move_in_at=move_in_at,
            school="PURDUE", destinations=["ORD"], school_address=purdue.address,
        )

    flight = FlightOption(
        airline="Korean Air", flight_number="KE 37", origin="ICN", destination="ORD",
        departs_at=land - timedelta(hours=13), arrives_at=land, stops=0, price_usd=1000,
    )
    # Move-in exactly when they'd reach campus (Eastern): kept. One minute earlier: dropped.
    assert rank_all([flight], trip(ready_on_campus))
    assert rank_all([flight], trip(ready_on_campus - timedelta(minutes=1))) == []
    # Had we compared in Chicago time, the cut-off would be an hour off.
    assert ready_on_campus.hour == (land + timedelta(minutes=90 + ride.duration_min)).hour + 1
