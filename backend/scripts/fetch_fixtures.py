"""Save real SerpApi responses to fixtures/ so tests and dev never spend quota.

Each run costs one SerpApi search per request below (free tier: 250/month).

    python scripts/fetch_fixtures.py
"""
import json
import os
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

BACKEND = Path(__file__).resolve().parents[1]
FIXTURES = BACKEND / "fixtures"
SERPAPI_URL = "https://serpapi.com/search.json"

FLIGHT_DATES = ["2027-01-15", "2027-01-16"]
HOTEL_CHECK_IN, HOTEL_CHECK_OUT = "2027-01-16", "2027-01-18"


def flight_params(outbound_date: str) -> dict:
    return {
        "engine": "google_flights",
        "departure_id": "ICN",
        "arrival_id": "JFK,EWR",  # one search covers both airports
        "outbound_date": outbound_date,
        "type": "2",  # one-way
        "travel_class": "1",  # economy
        "adults": "1",
        "currency": "USD",
        "hl": "en",
    }


def hotel_params() -> dict:
    return {
        "engine": "google_hotels",
        "q": "hotels near Washington Square Park, New York",
        "check_in_date": HOTEL_CHECK_IN,
        "check_out_date": HOTEL_CHECK_OUT,
        "adults": "1",
        "currency": "USD",
        "hl": "en",
        "gl": "us",
    }


def fetch(params: dict, api_key: str) -> dict:
    response = httpx.get(SERPAPI_URL, params={**params, "api_key": api_key}, timeout=60)
    response.raise_for_status()
    data = response.json()
    if "error" in data:
        raise RuntimeError(data["error"])
    return data


def save(name: str, data: dict, api_key: str) -> None:
    text = json.dumps(data, indent=2, ensure_ascii=False)
    if api_key in text:  # never write the key into a committed file
        text = text.replace(api_key, "REDACTED")
    (FIXTURES / name).write_text(text)
    print(f"saved fixtures/{name}")


def main() -> None:
    load_dotenv(BACKEND / ".env")
    api_key = os.environ.get("SERPAPI_API_KEY")
    if not api_key:
        sys.exit("SERPAPI_API_KEY is not set in backend/.env")

    FIXTURES.mkdir(exist_ok=True)
    for day in FLIGHT_DATES:
        save(f"google_flights_ICN_JFK-EWR_{day}.json", fetch(flight_params(day), api_key), api_key)
    save(
        f"google_hotels_washington-square_{HOTEL_CHECK_IN}_{HOTEL_CHECK_OUT}.json",
        fetch(hotel_params(), api_key),
        api_key,
    )


if __name__ == "__main__":
    main()
