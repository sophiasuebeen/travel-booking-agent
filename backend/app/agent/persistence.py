"""Save trips and plans to Postgres from the agent tools.

A plan is saved as a draft; the user confirms it in the web app (POST /api/plans/{id}/confirm).

Saving is best effort for trips (the conversation can continue without it),
but a plan we can't save is reported so the user isn't promised a link that
doesn't exist.
"""
import logging
import uuid
from decimal import Decimal

from sqlalchemy import select

from app.db import SessionLocal
from app.db_models import ConversationSession, Plan, Trip
from app.models import ArrivalPlan, TripParams

log = logging.getLogger(__name__)


def save_trip(session_id: str, school: str, trip: TripParams) -> uuid.UUID | None:
    """Create or update the trip for this conversation."""
    try:
        with SessionLocal.begin() as db:
            row = db.scalar(select(Trip).where(Trip.session_id == session_id))
            if row is None:
                row = Trip(session_id=session_id)
                db.add(row)
            row.school = school
            row.school_address = trip.school_address
            row.move_in_at = trip.move_in_at
            row.date_from = trip.date_from
            row.date_to = trip.date_to
            row.large_suitcases = trip.large_suitcases
            db.flush()
            return row.id
    except Exception as e:  # noqa: BLE001
        log.warning("could not save trip: %s", e)
        return None


def save_plan(session_id: str, plan: ArrivalPlan) -> uuid.UUID | None:
    try:
        with SessionLocal.begin() as db:
            trip = db.scalar(select(Trip).where(Trip.session_id == session_id))
            if trip is None:
                return None
            conversation = db.get(ConversationSession, session_id)
            row = Plan(
                trip_id=trip.id,
                user_id=conversation.user_id if conversation else None,
                flight=plan.flight.model_dump(mode="json"),
                hotel=plan.hotel.model_dump(mode="json") if plan.hotel else None,
                ride=plan.ride.model_dump(mode="json"),
                total_usd=Decimal(str(round(plan.total_usd, 2))),
                status="draft",
            )
            db.add(row)
            db.flush()
            return row.id
    except Exception as e:  # noqa: BLE001
        log.warning("could not save plan: %s", e)
        return None
