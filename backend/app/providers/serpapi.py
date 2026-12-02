"""SerpApi client. Reads saved fixtures by default; calls the API only when USE_FIXTURES=0.

Fixture file names match scripts/fetch_fixtures.py.
"""
import json
import os
from datetime import date
from pathlib import Path

import httpx

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
SERPAPI_URL = "https://serpapi.com/search.json"


def use_fixtures() -> bool:
    return os.environ.get("USE_FIXTURES", "1") != "0"


def fetch_flights(origin: str, destinations: list[str], day: date) -> dict | None:
    """Raw Google Flights results for one origin, a set of destinations and one day.

    Returns None in fixture mode when no fixture exists for that day.
    """
    if use_fixtures():
        path = FIXTURES / f"google_flights_{origin}_{'-'.join(destinations)}_{day.isoformat()}.json"
        return json.loads(path.read_text()) if path.exists() else None

    params = {
        "engine": "google_flights",
        "departure_id": origin,
        "arrival_id": ",".join(destinations),
        "outbound_date": day.isoformat(),
        "type": "2",  # one-way
        "travel_class": "1",  # economy
        "adults": "1",
        "currency": "USD",
        "hl": "en",
        "api_key": os.environ["SERPAPI_API_KEY"],
    }
    response = httpx.get(SERPAPI_URL, params=params, timeout=60)
    response.raise_for_status()
    return response.json()
