"""API tests. The chat test replaces the LLM with a fake runner so it is fast and free."""
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from google.adk.events import Event, EventActions
from google.genai import types

from app.agent import state as S
from app.db import SessionLocal
from app.db_models import Plan, Trip
from app.schools import SCHOOLS


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("SESSION_STORE", "memory")
    from app.main import app

    with TestClient(app, headers={"Origin": "http://localhost:5173"}) as c:
        yield c


class FakeEvent:
    def __init__(self, text):
        self.content = types.Content(role="model", parts=[types.Part(text=text)])

    def get_function_calls(self):
        return []

    def is_final_response(self):
        return True


def fake_runner(sessions, reply, tool_state):
    async def run_async(*, user_id, session_id, new_message, state_delta=None):
        # Tools change state through events; record one the same way ADK does.
        session = await sessions.get_session(app_name="arrival", user_id=user_id, session_id=session_id)
        await sessions.append_event(
            session, Event(author="arrival", invocation_id="test", actions=EventActions(state_delta=tool_state))
        )
        yield FakeEvent(reply)

    return SimpleNamespace(run_async=run_async)


def test_chat_creates_a_session_and_returns_state(client):
    app = client.app
    app.state.runner = fake_runner(
        app.state.sessions, "Here are 3 flights.", {S.STAGE: "choosing_flight", S.FLIGHT_OPTIONS: [{"x": 1}]}
    )
    first = client.post("/api/chat", json={"message": "hi"}).json()
    assert first["reply"] == "Here are 3 flights."
    assert first["stage"] == "choosing_flight"
    assert first["flight_options"] == [{"x": 1}]
    assert first["trip"] is None

    second = client.post("/api/chat", json={"message": "again", "session_id": first["session_id"]}).json()
    assert second["session_id"] == first["session_id"]


def test_unknown_session_id_starts_a_new_session(client):
    app = client.app
    app.state.runner = fake_runner(app.state.sessions, "Hi!", {})
    res = client.post("/api/chat", json={"message": "hi", "session_id": "does-not-exist"}).json()
    assert res["session_id"] != "does-not-exist"
    assert res["stage"] == "collecting"


def test_get_plan(client):
    with SessionLocal.begin() as db:
        trip = Trip(
            session_id="api-test",
            school="NYU",
            school_address="70 Washington Square S",
            move_in_at=datetime(2027, 1, 18, 15, 0, tzinfo=timezone.utc),
            date_from=date(2027, 1, 15),
            date_to=date(2027, 1, 16),
        )
        db.add(trip)
        db.flush()
        plan = Plan(trip_id=trip.id, flight={"price_usd": 632}, hotel=None, ride={}, total_usd=Decimal("722.50"))
        db.add(plan)
        db.flush()
        plan_id = plan.id

    res = client.get(f"/api/plans/{plan_id}")
    assert res.status_code == 200
    assert res.json()["total_usd"] == 722.5


def _saved_plan(session_id: str) -> uuid.UUID:
    with SessionLocal.begin() as db:
        trip = Trip(
            session_id=session_id,
            school="NYU",
            school_address="70 Washington Square S",
            move_in_at=datetime(2027, 1, 18, 15, 0, tzinfo=timezone.utc),
            date_from=date(2027, 1, 15),
            date_to=date(2027, 1, 16),
        )
        db.add(trip)
        db.flush()
        plan = Plan(
            trip_id=trip.id,
            flight={
                "airline": "Korean Air", "flight_number": "KE 81", "origin": "ICN", "destination": "JFK",
                "departs_at": "2027-01-16T10:00:00+09:00", "arrives_at": "2027-01-16T11:00:00-05:00",
                "stops": 0, "price_usd": 632, "booking_url": None,
            },
            hotel=None,
            ride={
                "from_airport": "JFK", "vehicle": "UberXL", "low_usd": 80, "high_usd": 100, "mid_usd": 90,
                "duration_min": 60, "late_night": False, "deeplink": "https://m.uber.com/x",
            },
            total_usd=Decimal("722.00"),
        )
        db.add(plan)
        db.flush()
        return plan.id


def test_confirm_plan_marks_it_confirmed(client):
    plan_id = _saved_plan("confirm-test")
    assert client.get(f"/api/plans/{plan_id}").json()["status"] == "draft"
    res = client.post(f"/api/plans/{plan_id}/confirm")
    assert res.status_code == 200
    assert res.json()["status"] == "confirmed"
    assert res.json()["move_in_at"] == "2027-01-18T10:00:00-05:00"  # campus time, not UTC
    assert client.post(f"/api/plans/{plan_id}/confirm").status_code == 200  # idempotent
    assert client.post(f"/api/plans/{uuid.uuid4()}/confirm").status_code == 404


def test_plan_calendar_is_an_ics_file_without_an_access_code(client, monkeypatch):
    monkeypatch.setenv("APP_ACCESS_CODE", "s3cret")
    plan_id = _saved_plan("ics-test")
    res = client.get(f"/api/plans/{plan_id}/calendar.ics")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/calendar")
    assert "BEGIN:VCALENDAR" in res.text
    assert "DTSTART:20270118T150000Z" in res.text  # move-in
    assert "DTSTART:20270116T173000Z" in res.text  # ride: 11:00 EST landing + 90 min
    assert client.get(f"/api/plans/{uuid.uuid4()}/calendar.ics").status_code == 404


def test_missing_plan_is_404(client):
    assert client.get(f"/api/plans/{uuid.uuid4()}").status_code == 404


def test_health_is_degraded_without_redis(client):
    # conftest points REDIS_URL at a closed port; the DB (SQLite) is up.
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["database"] == "ok"
    assert res.json()["status"] == "degraded"


def test_access_code_is_required_when_set(client, monkeypatch):
    monkeypatch.setenv("APP_ACCESS_CODE", "s3cret")
    app = client.app
    app.state.runner = fake_runner(app.state.sessions, "Hi!", {})
    assert client.post("/api/chat", json={"message": "hi"}).status_code == 401
    assert client.post("/api/chat", json={"message": "hi"}, headers={"X-Access-Code": "nope"}).status_code == 401
    assert client.post("/api/chat", json={"message": "hi"}, headers={"X-Access-Code": "s3cret"}).status_code == 200
    assert client.get(f"/api/plans/{uuid.uuid4()}").status_code == 401
    assert client.post(f"/api/plans/{uuid.uuid4()}/confirm").status_code == 401
    assert client.get("/health").status_code == 200  # monitoring stays open


def test_schools_and_departure_range(client):
    schools = client.get("/api/schools").json()
    keys = [s["key"] for s in schools]
    assert keys == list(SCHOOLS) and keys[0] == "NYU" and "TUFTS" in keys
    r = client.get("/api/departure-range", params={"move_in": "2030-01-18"}).json()
    assert r == {"date_from": "2030-01-12", "date_to": "2030-01-18", "max_days": 7}


def test_agent_failure_returns_503_not_500(client):
    async def run_async(**kwargs):
        raise RuntimeError("504 DEADLINE_EXCEEDED")
        yield  # pragma: no cover

    client.app.state.runner = SimpleNamespace(run_async=run_async)
    res = client.post("/api/chat", json={"message": "hi"})
    assert res.status_code == 503


def test_chat_accepts_a_language_and_rejects_unknown_ones(client):
    app = client.app
    app.state.runner = fake_runner(app.state.sessions, "Hi!", {})
    assert client.post("/api/chat", json={"message": "hi", "lang": "en"}).status_code == 200
    assert client.post("/api/chat", json={"message": "hi", "lang": "fr"}).status_code == 422


def test_chat_returns_the_saved_trip(client):
    app = client.app
    trip = {"school": "NYU", "move_in_at": "2027-01-18T10:00:00-05:00", "large_suitcases": 2}
    app.state.runner = fake_runner(app.state.sessions, "Saved.", {S.STAGE: "choosing_flight", S.TRIP: trip})
    assert client.post("/api/chat", json={"message": "hi"}).json()["trip"] == trip
