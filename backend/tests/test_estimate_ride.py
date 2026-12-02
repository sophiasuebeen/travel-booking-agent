from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.tools.estimate_ride import estimate_ride

NY = ZoneInfo("America/New_York")
SEOUL = ZoneInfo("Asia/Seoul")
NYU = "70 Washington Square S, New York, NY"


def ride(airport="JFK", at=datetime(2027, 1, 16, 15, 0, tzinfo=NY), bags=2):
    return estimate_ride(airport, NYU, at, bags)


def test_returns_a_rounded_range():
    r = ride()
    assert r.low_usd < r.high_usd
    assert r.low_usd % 5 == 0 and r.high_usd % 5 == 0
    assert r.vehicle == "UberX"
    assert r.late_night is False


def test_three_large_suitcases_needs_xl_and_costs_more():
    x = ride(bags=2)
    xl = ride(bags=3)
    assert xl.vehicle == "UberXL"
    assert xl.low_usd > x.low_usd


def test_late_night_widens_the_high_end_only():
    day = ride(at=datetime(2027, 1, 16, 15, 0, tzinfo=NY))
    night = ride(at=datetime(2027, 1, 16, 23, 30, tzinfo=NY))
    assert night.late_night is True
    assert night.low_usd == day.low_usd
    assert night.high_usd > day.high_usd


def test_late_night_uses_airport_local_time():
    # 13:30 in Seoul is 23:30 the previous day in New York.
    r = ride(at=datetime(2027, 1, 17, 13, 30, tzinfo=SEOUL))
    assert r.late_night is True


@pytest.mark.parametrize("hour,expected", [(21, False), (22, True), (4, True), (5, False)])
def test_late_night_boundaries(hour, expected):
    assert ride(at=datetime(2027, 1, 16, hour, 0, tzinfo=NY)).late_night is expected


def test_ewr_toll_outweighs_its_shorter_trip():
    assert ride("EWR").low_usd > ride("JFK").low_usd


def test_airport_code_is_case_insensitive():
    assert ride("jfk").from_airport == "JFK"


def test_rejects_naive_datetime():
    with pytest.raises(ValueError, match="timezone-aware"):
        ride(at=datetime(2027, 1, 16, 15, 0))


def test_rejects_unknown_airport():
    with pytest.raises(ValueError, match="unsupported airport"):
        ride("LGA")


def test_summary_is_one_line_with_range():
    s = ride().summary()
    assert "\n" not in s
    assert "$" in s and "-" in s


def test_deeplink_encodes_address():
    assert "Washington%20Square" in ride().deeplink
