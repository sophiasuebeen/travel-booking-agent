"""Authentication and ownership contracts with mocked Google and in-memory Redis."""
import secrets
import uuid
from types import SimpleNamespace

import pytest
import redis
from fastapi.testclient import TestClient
from google.auth.exceptions import TransportError
from sqlalchemy import func, select

from app import auth as auth_module
from app.auth import COOKIE_NAME, session_key
from app.db import SessionLocal
from app.db_models import ConversationSession, Plan, User
from tests.test_api import _saved_plan, fake_runner


class FakeRedis:
    def __init__(self):
        self.entries = {}
        self.now = 0

    def set(self, key, value, *, ex):
        self.entries[key] = (value.encode(), self.now + ex)
        return True

    def get(self, key):
        entry = self.entries.get(key)
        return entry[0] if entry and entry[1] > self.now else None

    def delete(self, key):
        return int(self.entries.pop(key, None) is not None)


@pytest.fixture
def auth(monkeypatch):
    monkeypatch.setenv("SESSION_STORE", "memory")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client")
    monkeypatch.setenv("ALLOWED_EMAILS", "a@example.com, B@example.com")
    monkeypatch.setenv("APP_ACCESS_CODE", "legacy-code")
    monkeypatch.setenv("AUTH_SESSION_TTL_SECONDS", "3600")
    monkeypatch.setenv("AUTH_COOKIE_SECURE", "false")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")
    store = FakeRedis()
    monkeypatch.setattr(auth_module.cache, "client", lambda: store)
    prefix = str(uuid.uuid4())
    claims = {k: {"sub": prefix + k, "email": k + "@example.com", "email_verified": True,
                  "aud": "test-client", "name": "User " + k, "picture": "https://example.com/" + k + ".png"}
              for k in ("a", "b")}
    calls = []

    def verify(token, request, audience):
        calls.append(audience)
        if token == "google-down":
            raise TransportError("network down")
        if token not in claims:
            raise ValueError("invalid token")
        return dict(claims[token])

    monkeypatch.setattr(auth_module.id_token, "verify_oauth2_token", verify)
    from app.main import app
    with TestClient(app, base_url="http://localhost", headers={"X-Requested-With": "XMLHttpRequest"}) as client:
        app.state.runner = fake_runner(app.state.sessions, "Hello", {})
        yield SimpleNamespace(client=client, store=store, claims=claims, calls=calls)


def login(auth, credential="a"):
    return auth.client.post("/api/auth/google", json={"credential": credential})


def owned_plan(user_id, *, confirmed=True):
    plan_id = _saved_plan(str(uuid.uuid4()))
    with SessionLocal.begin() as db:
        row = db.get(Plan, plan_id)
        row.user_id = uuid.UUID(user_id) if user_id else None
        row.status = "confirmed" if confirmed else "draft"
    return str(plan_id)


def test_first_login_creates_account_and_opaque_expiring_cookie(auth):
    response = login(auth)
    assert response.status_code == 200
    user = response.json()["user"]
    assert set(user) == {"id", "email", "name", "picture"}
    assert user["email"] == "a@example.com"
    assert auth.calls == ["test-client"]
    token = auth.client.cookies[COOKIE_NAME]
    assert len(token) == 43 and token != user["id"]
    assert auth.store.get(session_key(token)) == user["id"].encode()
    assert token not in next(iter(auth.store.entries))
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Max-Age=3600" in cookie
    assert "Secure" not in cookie
    assert response.headers["cache-control"] == "no-store"
    with SessionLocal() as db:
        row = db.get(User, uuid.UUID(user["id"]))
        assert row.google_sub == auth.claims["a"]["sub"]


def test_relogin_reuses_google_sub_updates_profile_and_rotates_session(auth):
    first = login(auth).json()["user"]
    old_token = auth.client.cookies[COOKIE_NAME]
    auth.claims["a"]["email"] = "b@example.com"
    auth.claims["a"]["name"] = "Changed name"
    second = login(auth).json()["user"]
    assert first["id"] == second["id"]
    assert second["email"] == "b@example.com" and second["name"] == "Changed name"
    assert auth.client.cookies[COOKIE_NAME] != old_token
    assert auth.store.get(session_key(old_token)) is None
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(User).where(
            User.google_sub == auth.claims["a"]["sub"])) == 1


@pytest.mark.parametrize("credential", ["bad-signature", "expired", "wrong-issuer", "wrong-audience", ""])
def test_invalid_tokens_are_401(auth, credential):
    assert login(auth, credential).status_code == 401
    assert not auth.store.entries


@pytest.mark.parametrize("field,value", [("email_verified", False), ("email_verified", "true"),
                                         ("aud", "another-client"), ("sub", ""), ("email", "")])
def test_invalid_claims_are_401(auth, field, value):
    auth.claims["a"][field] = value
    assert login(auth).status_code == 401


def test_unlisted_email_is_403_and_does_not_create_account(auth):
    auth.claims["a"]["email"] = "stranger@example.com"
    assert login(auth).status_code == 403
    with SessionLocal() as db:
        assert db.scalar(select(User).where(User.google_sub == auth.claims["a"]["sub"])) is None
    assert not auth.store.entries


def test_empty_allowlist_denies_login(auth, monkeypatch):
    monkeypatch.setenv("ALLOWED_EMAILS", "")
    assert login(auth).status_code == 403


def test_me_and_logout_revoke_session(auth):
    assert auth.client.get("/api/auth/me").status_code == 401
    user = login(auth).json()["user"]
    token = auth.client.cookies[COOKIE_NAME]
    assert auth.client.get("/api/auth/me").json() == {"user": user}
    response = auth.client.post("/api/auth/logout")
    assert response.status_code == 204 and not response.content
    assert auth.store.get(session_key(token)) is None
    assert COOKIE_NAME not in auth.client.cookies
    assert auth.client.get("/api/auth/me").status_code == 401
    auth.client.cookies.set(COOKIE_NAME, token)
    assert auth.client.get("/api/auth/me").status_code == 401
    assert auth.client.post("/api/auth/logout").status_code == 204


def test_session_expires(auth):
    login(auth)
    auth.store.now += 3601
    assert auth.client.get("/api/auth/me").status_code == 401
    assert auth.client.post("/api/chat", json={"message": "hello"}).status_code == 401


def test_secure_cookie_is_default_and_cannot_be_disabled_for_public_hosts(auth, monkeypatch):
    monkeypatch.delenv("AUTH_COOKIE_SECURE")
    assert "Secure" in login(auth).headers["set-cookie"]
    monkeypatch.setenv("AUTH_COOKIE_SECURE", "false")
    auth.client.base_url = "http://arrival.example.com"
    assert "Secure" in login(auth).headers["set-cookie"]


@pytest.mark.parametrize("ttl", ["", "0", "-1", "not-an-integer"])
def test_session_lifetime_must_be_configured(auth, monkeypatch, ttl):
    monkeypatch.setenv("AUTH_SESSION_TTL_SECONDS", ttl)
    assert login(auth).status_code == 503
    assert not auth.store.entries


def test_missing_client_id_and_google_network_errors_are_503(auth, monkeypatch):
    assert login(auth, "google-down").status_code == 503
    monkeypatch.delenv("GOOGLE_CLIENT_ID")
    assert login(auth).status_code == 503


def test_redis_failure_never_authenticates(auth, monkeypatch):
    def fail(*args, **kwargs):
        raise redis.ConnectionError("unavailable")
    monkeypatch.setattr(auth.store, "set", fail)
    assert login(auth).status_code == 503
    assert auth.client.get("/api/auth/me").status_code == 401
    auth.client.cookies.set(COOKIE_NAME, secrets.token_urlsafe(32))
    monkeypatch.setattr(auth.store, "get", fail)
    assert auth.client.get("/api/auth/me").status_code == 503
    monkeypatch.setattr(auth.store, "delete", fail)
    assert auth.client.post("/api/auth/logout").status_code == 503


def test_csrf_checks_login_logout_chat_and_confirm(auth):
    # Allowed Origin works without the custom header.
    auth.client.headers.pop("X-Requested-With")
    assert login(auth).status_code == 403
    auth.client.headers["Origin"] = "http://localhost:5173"
    user = login(auth).json()["user"]
    plan_id = owned_plan(user["id"])
    assert auth.client.post("/api/chat", json={"message": "hello"}).status_code == 200
    auth.client.headers["Origin"] = "https://attacker.example"
    auth.client.headers["X-Requested-With"] = "XMLHttpRequest"
    assert login(auth).status_code == 403
    assert auth.client.post("/api/auth/logout").status_code == 403
    assert auth.client.post("/api/chat", json={"message": "hello"}).status_code == 403
    assert auth.client.post(f"/api/plans/{plan_id}/confirm").status_code == 403
    auth.client.headers["Origin"] = "null"
    assert auth.client.post("/api/auth/logout").status_code == 403
    auth.client.headers.pop("Origin")
    assert auth.client.post("/api/auth/logout").status_code == 204


def test_account_cannot_access_another_accounts_plans_or_conversations(auth):
    user_a = login(auth).json()["user"]
    a_plan = owned_plan(user_a["id"])
    a_chat = auth.client.post("/api/chat", json={"message": "hello"}).json()["session_id"]
    assert auth.client.post("/api/chat", json={"message": "again", "session_id": a_chat}).status_code == 200
    user_b = login(auth, "b").json()["user"]
    b_plan = owned_plan(user_b["id"])
    owned_plan(user_b["id"], confirmed=False)
    assert auth.client.get(f"/api/plans/{a_plan}").status_code == 404
    assert auth.client.post(f"/api/plans/{a_plan}/confirm").status_code == 404
    assert auth.client.post("/api/chat", json={"message": "hello", "session_id": a_chat}).status_code == 404
    assert auth.client.post("/api/chat", json={"message": "hello", "session_id": "unknown"}).status_code == 404
    assert [p["id"] for p in auth.client.get("/api/plans").json()] == [b_plan]
    assert auth.client.get(f"/api/plans/{b_plan}").json() == auth.client.get("/api/plans").json()[0]
    # A valid legacy code cannot override an authenticated account's ownership scope.
    assert auth.client.get(f"/api/plans/{a_plan}", headers={"X-Access-Code": "legacy-code"}).status_code == 404
    login(auth)
    assert auth.client.get(f"/api/plans/{b_plan}").status_code == 404
    assert auth.client.post(f"/api/plans/{b_plan}/confirm").status_code == 404
    with SessionLocal() as db:
        owner = db.get(ConversationSession, a_chat)
        assert str(owner.user_id) == user_a["id"]


def test_code_only_flow_keeps_legacy_data_unowned_and_isolated(auth):
    legacy_plan = owned_plan(None, confirmed=False)
    assert auth.client.get(f"/api/plans/{legacy_plan}").status_code == 401
    auth.client.headers["X-Access-Code"] = "legacy-code"
    assert auth.client.get(f"/api/plans/{legacy_plan}").status_code == 200
    assert auth.client.post(f"/api/plans/{legacy_plan}/confirm").status_code == 200
    chat = auth.client.post("/api/chat", json={"message": "hello"}).json()["session_id"]
    assert auth.client.post("/api/chat", json={"message": "again", "session_id": chat}).status_code == 200
    assert auth.client.get("/api/plans").status_code == 401
    user = login(auth).json()["user"]
    user_plan = owned_plan(user["id"])
    user_chat = auth.client.post("/api/chat", json={"message": "hello"}).json()["session_id"]
    assert auth.client.get(f"/api/plans/{legacy_plan}").status_code == 404
    assert auth.client.post("/api/chat", json={"message": "hello", "session_id": chat}).status_code == 404
    auth.client.post("/api/auth/logout")
    assert auth.client.get(f"/api/plans/{user_plan}").status_code == 404
    assert auth.client.post("/api/chat", json={"message": "hello", "session_id": user_chat}).status_code == 404
    with SessionLocal() as db:
        assert db.get(Plan, uuid.UUID(legacy_plan)).user_id is None
        assert db.get(ConversationSession, chat).user_id is None


def test_signed_in_user_does_not_need_correct_access_code(auth):
    login(auth)
    auth.client.headers["X-Access-Code"] = "incorrect"
    assert auth.client.post("/api/chat", json={"message": "hello"}).status_code == 200


def test_login_does_not_claim_existing_unregistered_conversations(auth):
    import asyncio
    session = asyncio.run(auth.client.app.state.sessions.create_session(app_name="arrival", user_id="web"))
    login(auth)
    assert auth.client.post("/api/chat", json={"message": "hello", "session_id": session.id}).status_code == 404
    auth.client.post("/api/auth/logout")
    auth.client.headers["X-Access-Code"] = "legacy-code"
    assert auth.client.post("/api/chat", json={"message": "hello", "session_id": session.id}).status_code == 200


def test_cookie_cors_preflight_allows_only_configured_origins(auth):
    good = auth.client.options("/api/auth/me", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    assert good.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert good.headers["access-control-allow-credentials"] == "true"
    bad = auth.client.options("/api/auth/me", headers={
        "Origin": "https://attacker.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in bad.headers


def test_agent_persistence_assigns_new_plans_to_the_conversation_owner(auth):
    from app.agent.tools import choose_flight, confirm_plan, find_flights, set_trip_details
    user = login(auth).json()["user"]
    session_id = auth.client.post("/api/chat", json={"message": "hello"}).json()["session_id"]
    ctx = SimpleNamespace(state={}, session=SimpleNamespace(id=session_id))
    assert set_trip_details(
        move_in_date="2027-01-18", move_in_time="10:00", large_suitcases=2,
        date_from="2027-01-15", date_to="2027-01-16", tool_context=ctx,
    )["status"] == "ok"
    assert find_flights(tool_context=ctx)["status"] == "ok"
    assert choose_flight(1, tool_context=ctx)["status"] == "ok"
    assert confirm_plan(1, tool_context=ctx)["saved"] is True
    from app.agent import state as S
    plan_id = ctx.state[S.PLAN_ID]
    with SessionLocal() as db:
        assert str(db.get(Plan, uuid.UUID(plan_id)).user_id) == user["id"]
    assert auth.client.get(f"/api/plans/{plan_id}").status_code == 200
    assert auth.client.get("/api/plans").json() == []
    assert auth.client.post(f"/api/plans/{plan_id}/confirm").status_code == 200
    assert [p["id"] for p in auth.client.get("/api/plans").json()] == [plan_id]
    login(auth, "b")
    assert auth.client.get(f"/api/plans/{plan_id}").status_code == 404
    # Calendar authentication is intentionally unchanged in this rollout.
    assert auth.client.get(f"/api/plans/{plan_id}/calendar.ics").status_code == 200


def test_authenticated_chat_uses_the_adk_user_namespace(auth):
    import asyncio
    user = login(auth).json()["user"]
    session_id = auth.client.post("/api/chat", json={"message": "hello"}).json()["session_id"]
    sessions = auth.client.app.state.sessions
    assert asyncio.run(sessions.get_session(app_name="arrival", user_id="web", session_id=session_id)) is None
    assert asyncio.run(sessions.get_session(
        app_name="arrival", user_id=user["id"], session_id=session_id)) is not None


def test_config_exposes_only_the_public_client_id(auth, monkeypatch):
    assert auth.client.get("/api/auth/config").json() == {"google_client_id": "test-client"}
    monkeypatch.setenv("GOOGLE_CLIENT_ID", " ")
    assert auth.client.get("/api/auth/config").json() == {"google_client_id": None}
