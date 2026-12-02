"""The agent's tools, driven step by step with a fake ToolContext. No LLM involved."""
import json
import uuid
from datetime import date
from types import SimpleNamespace

import pytest

from sqlalchemy import select

from app.agent import state as S
from app.agent.tools import choose_flight, confirm_plan, find_flights, set_trip_details
from app.db import SessionLocal
from app.db_models import Plan, Trip


@pytest.fixture
def ctx(request):
    return SimpleNamespace(state={}, session=SimpleNamespace(id=request.node.name))


def set_trip(ctx, **overrides):
    args = dict(
        date_from="2027-01-15",
        date_to="2027-01-16",
        move_in_date="2027-01-18",
        move_in_time="10:00",
        large_suitcases=2,
    )
    return set_trip_details(**{**args, **overrides}, tool_context=ctx)


def test_full_flow_with_fixtures(ctx):
    assert set_trip(ctx)["status"] == "ok"
    assert ctx.state[S.STAGE] == "choosing_flight"

    flights = find_flights(tool_context=ctx)
    assert flights["status"] == "ok"
    assert 1 <= len(flights["options"]) <= 3
    assert flights["options"][0].startswith("1. ")
    # Hotel nights are priced from a real search for the night before move-in, not the $200 default.
    assert flights["hotel_nightly_estimate_usd"] < 200

    chosen = choose_flight(1, tool_context=ctx)
    assert chosen["status"] == "ok"
    assert chosen["hotels"][0].startswith("1. ")
    assert "$" in chosen["ride"]
    assert ctx.state[S.STAGE] == "choosing_hotel"

    plan = confirm_plan(1, tool_context=ctx)
    assert plan["status"] == "ok"
    assert plan["saved"] is True and ctx.state[S.PLAN_ID]
    assert plan["itinerary"][-1].startswith("Total about $")
    assert any("Move in" in line for line in plan["itinerary"])
    assert set(plan["booking_links"]) == {"flight", "hotel", "ride"}
    assert ctx.state[S.STAGE] == "done"


@pytest.mark.parametrize(
    "overrides,message",
    [
        (dict(date_to="2027-01-14"), "before date_from"),
        (dict(date_from="2027-01-01", date_to="2027-01-10"), "at most 7 days"),
        (dict(date_from="2027-01-19", date_to="2027-01-19"), "after move-in"),
        (dict(move_in_date="Jan 18"), "Invalid isoformat"),
        (dict(school="Stanford"), "unsupported school"),
    ],
)
def test_set_trip_details_returns_errors_the_model_can_explain(ctx, overrides, message):
    result = set_trip(ctx, **overrides)
    assert result["status"] == "error"
    assert message in result["message"]
    assert S.TRIP not in ctx.state


def test_tools_refuse_to_run_out_of_order(ctx):
    assert find_flights(tool_context=ctx)["status"] == "error"
    assert choose_flight(1, tool_context=ctx)["status"] == "error"
    assert confirm_plan(1, tool_context=ctx)["status"] == "error"


def test_choose_flight_rejects_bad_number(ctx):
    set_trip(ctx)
    find_flights(tool_context=ctx)
    assert choose_flight(9, tool_context=ctx)["status"] == "error"


def test_filters_that_remove_everything_suggest_relaxing(ctx):
    set_trip(ctx)
    assert find_flights(direct_only=True, latest_arrival_hour=1, tool_context=ctx)["status"] == "no_results"


def test_offline_mode_without_saved_dates_says_so(ctx):
    set_trip(ctx, date_from="2027-01-10", date_to="2027-01-11")  # no fixtures for these days
    result = find_flights(tool_context=ctx)
    assert result["status"] == "no_data"
    assert "2027-01-15" in result["message"] and "Offline mode" in result["message"]


def test_rejects_past_dates(ctx, monkeypatch):
    from app.agent import tools

    monkeypatch.setattr(tools, "_today", lambda: date(2027, 1, 16))
    result = set_trip(ctx)  # departs 2027-01-15, a day before "today"
    assert result["status"] == "error" and "in the past" in result["message"]


def test_instruction_tells_the_model_today():
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from app.agent.agent import instruction

    today = datetime.now(ZoneInfo("Asia/Seoul")).date().isoformat()
    text = instruction()
    assert today in text and "{today}" not in text


def test_state_is_json_serializable(ctx):
    set_trip(ctx)
    find_flights(tool_context=ctx)
    choose_flight(1, tool_context=ctx)
    confirm_plan(1, tool_context=ctx)
    json.dumps(ctx.state)  # ADK persists state as JSON


def test_trip_and_plan_are_saved_to_the_database(ctx):
    set_trip(ctx)
    find_flights(tool_context=ctx)
    choose_flight(1, tool_context=ctx)
    confirm_plan(1, tool_context=ctx)

    with SessionLocal() as db:
        plan = db.get(Plan, uuid.UUID(ctx.state[S.PLAN_ID]))
        assert plan.status == "draft"  # confirmed later by the user in the web app
        assert plan.trip.session_id == ctx.session.id
        assert float(plan.total_usd) > plan.flight["price_usd"]


def test_set_trip_twice_updates_the_same_trip(ctx):
    set_trip(ctx, large_suitcases=1)
    set_trip(ctx, large_suitcases=3)
    with SessionLocal() as db:
        rows = db.scalars(select(Trip).where(Trip.session_id == ctx.session.id)).all()
        assert len(rows) == 1 and rows[0].large_suitcases == 3


def test_preferred_airlines_are_numbered_after_the_top_picks(ctx):
    result = set_trip(ctx, preferred_airlines=["대한항공", "에어프레미아", "Pan Am"])
    assert result["preferred_airlines"] == ["Korean Air", "Air Premia"]
    assert result["unrecognized_airlines"] == ["Pan Am"]

    flights = find_flights(tool_context=ctx)
    preferred = flights["preferred_airline_options"]
    assert preferred[0].startswith(f"{len(flights['options']) + 1}. ")
    assert all("Preferred airline" in line for line in preferred)

    # The user can pick a preferred option by its number.
    chosen = choose_flight(len(flights["options"]) + 1, tool_context=ctx)
    assert chosen["status"] == "ok"


def test_nonstop_premium_is_saved_with_the_trip_and_used_by_find_flights(ctx):
    # In the fixtures the cheapest nonstop costs ~$300 more in total, so $400 flips option 1.
    set_trip(ctx, direct_premium_usd=400)
    assert ctx.state[S.TRIP]["direct_premium_usd"] == 400
    with_premium = find_flights(tool_context=ctx)["options"]
    without = find_flights(direct_premium_usd=0, tool_context=ctx)["options"]  # explicit override
    assert "direct" in with_premium[0]
    assert with_premium != without


def test_negative_nonstop_premium_is_rejected(ctx):
    assert set_trip(ctx, direct_premium_usd=-5)["status"] == "error"


def test_ride_goes_to_the_chosen_hotel(ctx):
    set_trip(ctx)
    find_flights(tool_context=ctx)
    choose_flight(1, tool_context=ctx)
    hotel_name = ctx.state[S.HOTEL_OPTIONS][0]["name"]
    plan = confirm_plan(1, tool_context=ctx)
    assert ctx.state[S.PLAN]["ride"]["destination"].startswith(hotel_name)
    assert any(f"Arrive at {hotel_name}" in line for line in plan["itinerary"])
    assert "Washington" not in plan["booking_links"]["ride"]


def test_required_hotel_cannot_be_skipped(ctx):
    set_trip(ctx)
    find_flights(tool_context=ctx)
    choose_flight(1, tool_context=ctx)
    assert ctx.state[S.SELECTED_FLIGHT]["hotel_nights"] > 0
    assert confirm_plan(0, tool_context=ctx)["status"] == "error"
    assert ctx.state[S.PLAN] is None


@pytest.mark.parametrize("change", ["trip", "search", "flight"])
def test_changes_invalidate_the_previous_plan(ctx, change):
    set_trip(ctx)
    find_flights(tool_context=ctx)
    choose_flight(1, tool_context=ctx)
    confirm_plan(1, tool_context=ctx)
    assert ctx.state[S.PLAN_ID]

    if change == "trip":
        set_trip(ctx, large_suitcases=3)
        assert ctx.state[S.FLIGHT_OPTIONS] == []
    elif change == "search":
        find_flights(tool_context=ctx)
    else:
        choose_flight(2, tool_context=ctx)

    assert ctx.state[S.PLAN] is None
    assert ctx.state[S.PLAN_ID] is None
    if change != "flight":
        assert confirm_plan(1, tool_context=ctx)["status"] == "error"
        assert ctx.state[S.HOTEL_OPTIONS] is None
        assert ctx.state[S.RIDE] is None


def test_hotel_ride_uses_the_campus_locality(ctx):
    set_trip(ctx)
    find_flights(tool_context=ctx)
    choose_flight(1, tool_context=ctx)
    # Exercise a non-NYC campus without making an external hotel search.
    ctx.state[S.TRIP]["school"] = "UCLA"
    ctx.state[S.HOTEL_OPTIONS][0]["name"] = "Campus Hotel"
    confirm_plan(1, tool_context=ctx)
    assert ctx.state[S.PLAN]["ride"]["destination"] == "Campus Hotel, Los Angeles, CA 90095"


def test_web_client_gets_the_short_reply_note():
    from app.agent.agent import instruction

    assert "## Web app" not in instruction(SimpleNamespace(state={}))
    assert "## Web app" in instruction(SimpleNamespace(state={"client": "web"}))


def test_departure_range_defaults_to_the_week_before_move_in(ctx, monkeypatch):
    from app.agent import tools

    monkeypatch.setattr(tools, "_today", lambda: date(2027, 1, 1))
    result = set_trip_details("2027-01-18", "10:00", 2, tool_context=ctx)
    assert result["status"] == "ok"
    assert result["departure_range"] == "2027-01-12..2027-01-18"
    assert "can change it" in result["note"]
    assert ctx.state[S.TRIP]["date_from"] == "2027-01-12"


def test_user_dates_override_the_default(ctx):
    result = set_trip(ctx)  # passes 2027-01-15..2027-01-16 explicitly
    assert result["departure_range"] == "2027-01-15..2027-01-16"
    assert "note" not in result


def test_fallback_model_answers_when_the_main_model_fails(monkeypatch):
    import asyncio

    from google.adk.models import LlmRequest

    from app.agent import fallback

    seen = []

    class FakeGemini:
        async def generate_content_async(self, request, stream=False):
            seen.append(request.model)
            yield "fallback reply"

    monkeypatch.setattr(fallback, "_fallback", FakeGemini())
    request = LlmRequest(model="gemini-3.5-flash")
    result = asyncio.run(fallback.use_fallback_model(None, request, TimeoutError("504")))
    assert result == "fallback reply"
    assert seen == [fallback.FALLBACK_MODEL]
    assert request.model == "gemini-3.5-flash"  # original request untouched

    # If the fallback itself fails, don't loop.
    failed = LlmRequest(model=fallback.FALLBACK_MODEL)
    assert asyncio.run(fallback.use_fallback_model(None, failed, TimeoutError())) is None


def test_language_choice_is_added_to_the_instruction():
    from app.agent.agent import instruction

    assert "Reply in English" in instruction(SimpleNamespace(state={"client": "web", "lang": "en"}))
    assert "Reply in Korean" in instruction(SimpleNamespace(state={"client": "web", "lang": "ko"}))
    assert "## Language" not in instruction(SimpleNamespace(state={}))
