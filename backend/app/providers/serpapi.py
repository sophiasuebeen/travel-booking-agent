"""SerpApi client. Reads saved fixtures by default; calls the API only when USE_FIXTURES=0.

In fixture mode a missing fixture returns None instead of spending quota.
"""
import json
import os
from datetime import date
from pathlib import Path

import httpx

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
SERPAPI_URL = "https://serpapi.com/search.json"

# Hotel searches are keyed by a short place name. v1 supports one school.
HOTEL_QUERIES = {
    "NYU": "hotels near Washington Square Park, New York",
}


def use_fixtures() -> bool:
    return os.environ.get("USE_FIXTURES", "1") != "0"


def flights_fixture_path(origin: str, destinations: list[str], day: date) -> Path:
    return FIXTURES / f"google_flights_{origin}_{'-'.join(destinations)}_{day.isoformat()}.json"


def hotels_fixture_path(near: str, check_in: date, check_out: date) -> Path:
    return FIXTURES / f"google_hotels_{near}_{check_in.isoformat()}_{check_out.isoformat()}.json"


def _get(params: dict) -> dict:
    response = httpx.get(
        SERPAPI_URL, params={**params, "api_key": os.environ["SERPAPI_API_KEY"]}, timeout=60
    )
    response.raise_for_status()
    data = response.json()
    if "error" in data:
        raise RuntimeError(f"SerpApi error: {data['error']}")
    return data


def _read(path: Path) -> dict | None:
    return json.loads(path.read_text()) if path.exists() else None


def fetch_flights(origin: str, destinations: list[str], day: date) -> dict | None:
    """Raw Google Flights results for one origin, a set of destinations and one day."""
    if use_fixtures():
        return _read(flights_fixture_path(origin, destinations, day))
    return _get(
        {
            "engine": "google_flights",
            "departure_id": origin,
            "arrival_id": ",".join(destinations),  # one search covers both airports
            "outbound_date": day.isoformat(),
            "type": "2",  # one-way
            "travel_class": "1",  # economy
            "adults": "1",
            "currency": "USD",
            "hl": "en",
        }
    )


def fetch_hotels(near: str, check_in: date, check_out: date) -> dict | None:
    """Raw Google Hotels results near a known place for one stay."""
    if near not in HOTEL_QUERIES:
        raise ValueError(f"unsupported location: {near}")
    if use_fixtures():
        return _read(hotels_fixture_path(near, check_in, check_out))
    return _get(
        {
            "engine": "google_hotels",
            "q": HOTEL_QUERIES[near],
            "check_in_date": check_in.isoformat(),
            "check_out_date": check_out.isoformat(),
            "adults": "1",
            "currency": "USD",
            "hl": "en",
            "gl": "us",
        }
    )
