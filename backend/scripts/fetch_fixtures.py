"""Save real SerpApi responses to fixtures/ so tests and dev never spend quota.

Each missing fixture costs one SerpApi search (free tier: 250/month).
Existing files are skipped.

    python scripts/fetch_fixtures.py
"""
import json
import os
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.providers import serpapi  # noqa: E402

FLIGHT_DATES = [date(2027, 1, 15), date(2027, 1, 16)]
HOTEL_STAYS = [
    ("NYU", date(2027, 1, 16), date(2027, 1, 18)),
    ("NYU", date(2027, 1, 17), date(2027, 1, 18)),
]


def save(path: Path, data: dict, api_key: str) -> None:
    text = json.dumps(data, indent=2, ensure_ascii=False)
    if api_key in text:  # never write the key into a committed file
        text = text.replace(api_key, "REDACTED")
    path.write_text(text)
    print(f"saved {path.relative_to(BACKEND)}")


def main() -> None:
    load_dotenv(BACKEND / ".env")
    api_key = os.environ.get("SERPAPI_API_KEY")
    if not api_key:
        sys.exit("SERPAPI_API_KEY is not set in backend/.env")
    os.environ["USE_FIXTURES"] = "0"  # fetch_* would otherwise read the fixture we're about to write
    serpapi.FIXTURES.mkdir(exist_ok=True)

    for day in FLIGHT_DATES:
        path = serpapi.flights_fixture_path("ICN", ["JFK", "EWR"], day)
        if not path.exists():
            save(path, serpapi.fetch_flights("ICN", ["JFK", "EWR"], day), api_key)
    for near, check_in, check_out in HOTEL_STAYS:
        path = serpapi.hotels_fixture_path(near, check_in, check_out)
        if not path.exists():
            save(path, serpapi.fetch_hotels(near, check_in, check_out), api_key)


if __name__ == "__main__":
    main()
