"""Small query helpers so the agent and API don't write SQL inline."""
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db_models import Search

SERPAPI_MONTHLY_QUOTA = 250


def record_search(
    session: Session, engine: str, params: dict, *, cache_hit: bool, result_count: int, trip_id=None
) -> Search:
    search = Search(
        trip_id=trip_id, engine=engine, params=params, cache_hit=cache_hit, result_count=result_count
    )
    session.add(search)
    session.flush()
    return search


def api_calls_this_month(session: Session, now: datetime | None = None) -> int:
    """SerpApi calls that actually hit the API (cache misses) since the 1st of this month, UTC."""
    now = now or datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return session.scalar(
        select(func.count())
        .select_from(Search)
        .where(Search.cache_hit.is_(False), Search.created_at >= month_start)
    )


def quota_left(session: Session, now: datetime | None = None) -> int:
    return max(0, SERPAPI_MONTHLY_QUOTA - api_calls_this_month(session, now))
