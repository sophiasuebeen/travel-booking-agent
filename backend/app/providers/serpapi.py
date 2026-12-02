"""SerpApi client. Reads saved fixtures by default; calls the API only when USE_FIXTURES=0.

In fixture mode a missing fixture returns None instead of spending quota.
"""
import json
import logging
import os
from datetime import date
from pathlib import Path

import httpx

from app.providers import cache
from app.schools import get_school

log = logging.getLogger(__name__)

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
SERPAPI_URL = "https://serpapi.com/search.json"


def use_fixtures() -> bool:
    return os.environ.get("USE_FIXTURES", "1") != "0"


def flights_fixture_path(origin: str, destinations: list[str], day: date) -> Path:
    return FIXTURES / f"google_flights_{origin}_{'-'.join(destinations)}_{day.isoformat()}.json"


def available_flight_dates() -> list[date]:
    """Departure dates we have saved flight fixtures for."""
    return sorted(
        date.fromisoformat(p.stem.rsplit("_", 1)[-1]) for p in FIXTURES.glob("google_flights_*.json")
    )


def hotels_fixture_path(near: str, check_in: date, check_out: date) -> Path:
    return FIXTURES / f"google_hotels_{near}_{check_in.isoformat()}_{check_out.isoformat()}.json"


def _call_api(params: dict) -> dict:
    response = httpx.get(
        SERPAPI_URL, params={**params, "api_key": os.environ["SERPAPI_API_KEY"]}, timeout=60
    )
    response.raise_for_status()
    data = response.json()
    if "error" in data:
        raise RuntimeError(f"SerpApi error: {data['error']}")
    return data


def _log_search(params: dict, *, cache_hit: bool, data: dict) -> None:
    """Record the lookup in Postgres so we can track the monthly quota. Never fails the search."""
    try:
        from app.db import SessionLocal
        from app.repository import record_search

        count = len(data.get("best_flights", [])) + len(data.get("other_flights", [])) + len(
            data.get("properties", [])
        )
        with SessionLocal.begin() as session:
            record_search(session, params["engine"], params, cache_hit=cache_hit, result_count=count)
    except Exception as e:  # noqa: BLE001
        log.warning("could not record search: %s", e)


def _get(params: dict) -> dict:
    """Cached SerpApi call: Redis first, then the API (which costs quota)."""
    key = cache.cache_key(params)
    data = cache.get(key)
    if data is not None:
        _log_search(params, cache_hit=True, data=data)
        return data
    data = _call_api(params)
    cache.set(key, data)
    _log_search(params, cache_hit=False, data=data)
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
    school = get_school(near)
    if use_fixtures():
        return _read(hotels_fixture_path(near, check_in, check_out))
    return _get(
        {
            "engine": "google_hotels",
            "q": school.hotel_query,
            "check_in_date": check_in.isoformat(),
            "check_out_date": check_out.isoformat(),
            "adults": "1",
            "currency": "USD",
            "hl": "en",
            "gl": "us",
        }
    )
