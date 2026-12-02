"""FastAPI app: chat with the agent, read, confirm and export saved plans, health check.

ADK sessions live in Postgres (DatabaseSessionService), so a restart doesn't
lose conversations. Set SESSION_STORE=memory to keep them in memory instead.
"""
import hmac
import logging
import os
import uuid
from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from google.adk.runners import Runner
from google.adk.sessions import BaseSessionService, DatabaseSessionService, InMemorySessionService
from google.genai import types
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import text

from app.agent import state as S
from app.agent.agent import CLIENT, LANG, root_agent
from app.calendar_ics import plan_events, to_ics
from app.db import SessionLocal, database_url
from app.db_models import Plan
from app.models import ArrivalPlan, FlightOption, HotelOption, RideEstimate, TripParams
from app.providers import cache
from app.schools import SCHOOLS, get_school
from app.trip_dates import MAX_RANGE_DAYS, default_departure_range

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("arrival")

APP_NAME = "arrival"
USER_ID = "web"  # v1 has no accounts
# The agent never changes the buffer, so the default is the one the plan was built with.
DEFAULT_BUFFER_MIN: int = TripParams.model_fields["buffer_min"].default


def make_session_service() -> BaseSessionService:
    if os.environ.get("SESSION_STORE") == "memory":
        return InMemorySessionService()
    return DatabaseSessionService(db_url=database_url())


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.sessions = make_session_service()
    app.state.runner = Runner(agent=root_agent, app_name=APP_NAME, session_service=app.state.sessions)
    yield


app = FastAPI(title="arrival", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


def require_access_code(x_access_code: str | None = Header(default=None)) -> None:
    """A shared code keeps strangers from spending our SerpApi quota and Gemini budget.

    Off when APP_ACCESS_CODE is unset (local dev). /health stays open for monitoring.
    """
    expected = os.environ.get("APP_ACCESS_CODE")
    if not expected:
        return
    if not x_access_code or not hmac.compare_digest(x_access_code, expected):
        raise HTTPException(status_code=401, detail="access code required")


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None
    lang: Literal["ko", "en"] | None = None  # the language picked in the web app


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    stage: str
    flight_options: list[dict] = []
    hotel_options: list[dict] = []
    ride: dict | None = None
    plan: dict | None = None
    plan_id: str | None = None
    trip: dict | None = None  # what set_trip_details saved, so the web app can show and edit it


@app.post("/api/chat", response_model=ChatResponse, dependencies=[Depends(require_access_code)])
async def chat(body: ChatRequest, request: Request) -> ChatResponse:
    sessions: BaseSessionService = request.app.state.sessions
    runner: Runner = request.app.state.runner

    session = None
    if body.session_id:
        session = await sessions.get_session(app_name=APP_NAME, user_id=USER_ID, session_id=body.session_id)
    if session is None:
        session = await sessions.create_session(app_name=APP_NAME, user_id=USER_ID)

    message = types.Content(role="user", parts=[types.Part(text=body.message)])
    reply = []
    try:
        async for event in runner.run_async(
            user_id=USER_ID,
            session_id=session.id,
            new_message=message,
            state_delta={CLIENT: "web", **({LANG: body.lang} if body.lang else {})},
        ):
            for call in event.get_function_calls():
                log.info("session=%s tool=%s args=%s", session.id, call.name, dict(call.args or {}))
            if event.is_final_response() and event.content and event.content.parts:
                reply.append("".join(p.text or "" for p in event.content.parts))
    except Exception:
        # Both models failed (or something else broke). Keep the session; the user can resend.
        log.exception("session=%s agent turn failed", session.id)
        raise HTTPException(status_code=503, detail="The assistant is busy. Please try again.")

    # Re-read the session to get the state the tools wrote this turn.
    state = (await sessions.get_session(app_name=APP_NAME, user_id=USER_ID, session_id=session.id)).state
    return ChatResponse(
        session_id=session.id,
        reply="\n".join(reply).strip(),
        stage=state.get(S.STAGE, "collecting"),
        flight_options=state.get(S.FLIGHT_OPTIONS) or [],
        hotel_options=state.get(S.HOTEL_OPTIONS) or [],
        ride=state.get(S.RIDE),
        plan=state.get(S.PLAN),
        plan_id=state.get(S.PLAN_ID),
        trip=state.get(S.TRIP),
    )


@app.get("/api/schools")
def list_schools() -> list[dict]:
    """Schools the form can offer. Only ones we actually support."""
    return [
        {
            "key": s.key,
            "name": s.name,
            "address": s.address,
            "airports": list(s.airports),
            "aliases": list(s.aliases),
            "logo_url": s.logo_url,
        }
        for s in SCHOOLS.values()
    ]


@app.get("/api/departure-range")
def departure_range(move_in: date) -> dict:
    """Default departure days for a move-in date, so the form and the agent use one rule."""
    today = datetime.now(ZoneInfo("Asia/Seoul")).date()
    start, end = default_departure_range(move_in, today)
    return {"date_from": start.isoformat(), "date_to": end.isoformat(), "max_days": MAX_RANGE_DAYS}


def _move_in_at(plan: Plan) -> datetime:
    """Move-in in the campus time zone. The DB returns UTC (or, in SQLite tests, a naive UTC value)."""
    value = plan.trip.move_in_at
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(ZoneInfo(get_school(plan.trip.school).tz))


def _plan_json(plan: Plan) -> dict:
    school = get_school(plan.trip.school)
    return {
        "id": str(plan.id),
        "status": plan.status,
        "total_usd": float(plan.total_usd),
        "flight": plan.flight,
        "hotel": plan.hotel,
        "ride": plan.ride,
        "school": school.name,
        "move_in_at": _move_in_at(plan).isoformat(),
        "created_at": plan.created_at.isoformat(),
    }


def _load_plan(db, plan_id: uuid.UUID) -> Plan:
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="plan not found")
    return plan


@app.get("/api/plans/{plan_id}", dependencies=[Depends(require_access_code)])
def get_plan(plan_id: uuid.UUID) -> dict:
    with SessionLocal() as db:
        return _plan_json(_load_plan(db, plan_id))


@app.post("/api/plans/{plan_id}/confirm", dependencies=[Depends(require_access_code)])
def confirm_plan(plan_id: uuid.UUID) -> dict:
    """The user pressed "confirm": the plan moves from draft to their saved trips. Idempotent."""
    with SessionLocal.begin() as db:
        plan = _load_plan(db, plan_id)
        plan.status = "confirmed"
        db.flush()
        return _plan_json(plan)


@app.get("/api/plans/{plan_id}/calendar.ics")
def plan_calendar(plan_id: uuid.UUID) -> Response:
    """The plan as calendar events. No access code: calendar apps open this URL directly and
    can't send headers, and the plan id is an unguessable UUID. It spends no API quota."""
    with SessionLocal() as db:
        row = _load_plan(db, plan_id)
        plan = ArrivalPlan(
            flight=FlightOption.model_validate(row.flight),
            hotel=HotelOption.model_validate(row.hotel) if row.hotel else None,
            ride=RideEstimate.model_validate(row.ride),
        )
        school_address = row.trip.school_address
        move_in_at = _move_in_at(row)  # dates (hotel nights, move-in day) are campus dates
    events = plan_events(plan, move_in_at, DEFAULT_BUFFER_MIN, school_address)
    body = to_ics(events, uid_prefix=str(plan_id), now=datetime.now(timezone.utc))
    return Response(
        content=body,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'inline; filename="arrival-plan.ics"'},
    )


@app.get("/health")
def health() -> JSONResponse:
    """DB is required; Redis is optional (searches still work without the cache)."""
    checks = {}
    try:
        with SessionLocal() as db:
            db.execute(text("select 1"))
        checks["database"] = "ok"
    except Exception as e:  # noqa: BLE001
        checks["database"] = f"error: {e.__class__.__name__}"
    try:
        cache.client().ping()
        checks["redis"] = "ok"
    except Exception as e:  # noqa: BLE001
        checks["redis"] = f"error: {e.__class__.__name__}"

    healthy = checks["database"] == "ok"
    status = "ok" if healthy and checks["redis"] == "ok" else ("degraded" if healthy else "down")
    return JSONResponse({"status": status, **checks}, status_code=200 if healthy else 503)


# Serve the built web app (web/dist) from the same origin in production.
# Registered last so /api and /health take precedence.
WEB_DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if WEB_DIST.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")
