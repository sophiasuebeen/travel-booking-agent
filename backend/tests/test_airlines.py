import pytest

from app.airlines import canonical, operated_by
from app.models import FlightOption
from datetime import datetime
from zoneinfo import ZoneInfo


@pytest.mark.parametrize("said", ["대한항공", "KE", "ke", "Korean Air", " korean air "])
def test_korean_air_aliases(said):
    assert canonical(said) == "Korean Air"


@pytest.mark.parametrize("said", ["에어프레미아", "YP", "Air Premia"])
def test_air_premia_aliases(said):
    assert canonical(said) == "Air Premia"


def test_unknown_airline_is_none():
    assert canonical("Pan Am") is None


def _flight(airline, number):
    t = datetime(2027, 1, 16, 18, tzinfo=ZoneInfo("America/New_York"))
    return FlightOption(airline=airline, flight_number=number, origin="ICN", destination="JFK",
                        departs_at=t, arrives_at=t, stops=0, price_usd=1)


def test_operated_by_uses_first_leg():
    assert operated_by(_flight("Korean Air", "KE 93 / DL 5076"), ["Korean Air"])
    assert not operated_by(_flight("Delta", "DL 5076 / KE 93"), ["Korean Air"])
