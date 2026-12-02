import json
from datetime import date
from pathlib import Path

import pytest

from app.schools import SCHOOLS
from app.tools.search_hotels import parse_hotels, search_hotels, walk_minutes

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
NYU = (SCHOOLS["NYU"].lat, SCHOOLS["NYU"].lng)


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


def hotel(name, nightly, lat=NYU[0], lng=NYU[1], rating=4.0, kind="hotel"):
    return {
        "type": kind,
        "name": name,
        "rate_per_night": {"extracted_lowest": nightly},
        "gps_coordinates": {"latitude": lat, "longitude": lng},
        "overall_rating": rating,
        "link": f"https://example.com/{name}",
    }


def fake_fetch(*properties):
    calls = []

    def fetch(near, check_in, check_out):
        calls.append((near, check_in, check_out))
        return {"properties": list(properties)}

    fetch.calls = calls
    return fetch


def search(fetch, **kwargs):
    return search_hotels(date(2027, 1, 16), date(2027, 1, 18), fetch=fetch, **kwargs)


# --- parsing real SerpApi output ---


def test_parse_real_fixture_skips_vacation_rentals():
    raw = load("google_hotels_NYU_2027-01-16_2027-01-18.json")
    hotels = parse_hotels(raw, nights=2, school=NYU)
    rentals = sum(1 for p in raw["properties"] if p["type"] != "hotel")
    assert rentals > 0
    assert len(hotels) == len(raw["properties"]) - rentals
    assert all(h.nights == 2 and h.nightly_usd > 0 for h in hotels)


def test_hotel_on_the_park_is_a_short_walk():
    raw = load("google_hotels_NYU_2027-01-16_2027-01-18.json")
    hotels = {h.name: h for h in parse_hotels(raw, nights=2, school=NYU)}
    assert hotels["Washington Square Hotel"].walk_minutes <= 5


def test_walk_minutes_grows_with_distance():
    assert walk_minutes(NYU, NYU) == 0
    assert walk_minutes(NYU, (NYU[0] + 0.01, NYU[1])) > walk_minutes(NYU, (NYU[0] + 0.005, NYU[1]))


# --- filtering and ranking ---


def test_returns_cheapest_three_within_walking_distance():
    fetch = fake_fetch(
        hotel("A", 200), hotel("B", 120), hotel("C", 150), hotel("D", 300), hotel("FAR", 50, lat=NYU[0] + 0.05)
    )
    names = [h.name for h in search(fetch)]
    assert names == ["B", "C", "A"]


def test_filters_low_ratings_and_price_cap():
    fetch = fake_fetch(hotel("CHEAP_BAD", 80, rating=3.0), hotel("OK", 150), hotel("PRICEY", 400))
    assert [h.name for h in search(fetch, max_nightly_usd=200)] == ["OK"]


def test_total_is_nightly_times_nights():
    h = search(fake_fetch(hotel("A", 150)))[0]
    assert h.nights == 2 and h.total_usd == 300


def test_move_in_day_arrival_needs_no_hotel_and_no_search():
    fetch = fake_fetch(hotel("A", 150))
    assert search_hotels(date(2027, 1, 18), date(2027, 1, 18), fetch=fetch) == []
    assert fetch.calls == []  # don't spend API quota


def test_rejects_check_out_before_check_in():
    with pytest.raises(ValueError):
        search_hotels(date(2027, 1, 18), date(2027, 1, 16), fetch=fake_fetch())


def test_rejects_unknown_school():
    with pytest.raises(ValueError, match="unsupported school"):
        search_hotels(date(2027, 1, 16), date(2027, 1, 18), near="Stanford", fetch=fake_fetch())


def test_no_results_returns_empty_list():
    assert search_hotels(date(2027, 1, 16), date(2027, 1, 18), fetch=lambda *a: None) == []


# --- end to end with fixtures ---


@pytest.mark.parametrize("check_in,nights", [(date(2027, 1, 16), 2), (date(2027, 1, 17), 1)])
def test_search_hotels_with_fixtures(check_in, nights):
    top = search_hotels(check_in, date(2027, 1, 18))
    assert 1 <= len(top) <= 3
    assert all(h.nights == nights for h in top)
    assert [h.total_usd for h in top] == sorted(h.total_usd for h in top)
    assert all("\n" not in h.summary() for h in top)
