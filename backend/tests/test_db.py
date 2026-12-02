"""ORM and query tests on in-memory SQLite, so they run without Docker.

The Alembic migration itself is checked against real Postgres with
`alembic upgrade head` and `alembic check`.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base
from app.db_models import Plan, Search, Trip
from app.repository import SERPAPI_MONTHLY_QUOTA, api_calls_this_month, quota_left, record_search

NOW = datetime(2027, 1, 10, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def make_trip() -> Trip:
    return Trip(
        session_id="adk-session-1",
        school="NYU",
        school_address="70 Washington Square S, New York, NY",
        move_in_at=datetime(2027, 1, 18, 10, 0, tzinfo=ZoneInfo("America/New_York")),
        date_from=date(2027, 1, 14),
        date_to=date(2027, 1, 17),
    )


def test_trip_with_plan_and_searches_round_trips(session):
    trip = make_trip()
    session.add(trip)
    session.flush()
    session.add(
        Plan(
            trip_id=trip.id,
            flight={"flight_number": "KE 81", "price_usd": 1226},
            hotel=None,
            ride={"low_usd": 70, "high_usd": 95},
            total_usd=Decimal("1308.50"),
        )
    )
    record_search(session, "google_flights", {"date": "2027-01-15"}, cache_hit=False, result_count=11, trip_id=trip.id)
    session.commit()

    loaded = session.get(Trip, trip.id)
    assert loaded.large_suitcases == 2  # default
    assert loaded.plans[0].status == "draft"
    assert loaded.plans[0].hotel is None
    assert loaded.plans[0].total_usd == Decimal("1308.50")
    assert loaded.searches[0].params == {"date": "2027-01-15"}


def add_search(session, *, cache_hit: bool, at: datetime) -> None:
    session.add(Search(engine="google_flights", params={}, cache_hit=cache_hit, created_at=at))


def test_quota_counts_only_api_calls_this_month(session):
    add_search(session, cache_hit=False, at=NOW - timedelta(days=1))
    add_search(session, cache_hit=False, at=NOW - timedelta(days=2))
    add_search(session, cache_hit=True, at=NOW - timedelta(days=1))  # served from cache
    add_search(session, cache_hit=False, at=datetime(2026, 12, 31, 23, 0, tzinfo=timezone.utc))  # last month
    session.commit()

    assert api_calls_this_month(session, NOW) == 2
    assert quota_left(session, NOW) == SERPAPI_MONTHLY_QUOTA - 2


def test_quota_left_never_goes_negative(session):
    for _ in range(SERPAPI_MONTHLY_QUOTA + 5):
        add_search(session, cache_hit=False, at=NOW)
    session.commit()
    assert quota_left(session, NOW) == 0
