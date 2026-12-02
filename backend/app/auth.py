"""Google ID-token login and opaque Redis-backed browser sessions."""
import hashlib
import hmac
import os
import re
import secrets
import uuid
from dataclasses import dataclass

import redis
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db import SessionLocal
from app.db_models import User
from app.providers import cache

router = APIRouter(prefix="/api/auth", tags=["auth"])
COOKIE_NAME = "arrival_session"


def allowed_origins() -> list[str]:
    return [s.strip().rstrip("/") for s in os.environ.get(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",") if s.strip() and s.strip() != "*"]


def require_csrf(request: Request) -> None:
    """Reject untrusted browser origins; originless clients must send a custom header."""
    origin = request.headers.get("origin")
    if origin is not None:
        if origin in allowed_origins():
            return
    elif request.headers.get("x-requested-with") == "XMLHttpRequest":
        return
    raise HTTPException(status_code=403, detail="untrusted request origin")


def session_key(token: str) -> str:
    return "auth:session:" + hashlib.sha256(token.encode()).hexdigest()


def _redis_call(method: str, *args, **kwargs):
    try:
        return getattr(cache.client(), method)(*args, **kwargs)
    except redis.RedisError:
        # Authentication must fail closed, unlike the optional search cache.
        raise HTTPException(status_code=503, detail="authentication storage unavailable") from None


def session_user(request: Request) -> User | None:
    token = request.cookies.get(COOKIE_NAME)
    if not token or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
        return None
    raw = _redis_call("get", session_key(token))
    if not raw:
        return None
    try:
        user_id = uuid.UUID(raw.decode() if isinstance(raw, bytes) else raw)
    except (ValueError, TypeError, AttributeError):
        return None
    with SessionLocal() as db:
        return db.get(User, user_id)


def require_user(request: Request) -> User:
    user = session_user(request)
    if user is None:
        raise HTTPException(status_code=401, detail="login required")
    return user


@dataclass(frozen=True)
class Principal:
    user_id: uuid.UUID | None

    @property
    def adk_user_id(self) -> str:
        return str(self.user_id) if self.user_id else "web"


def require_principal(request: Request) -> Principal:
    user = session_user(request)
    if user is not None:
        principal = Principal(user.id)
    else:
        expected = os.environ.get("APP_ACCESS_CODE")
        supplied = request.headers.get("x-access-code", "")
        if expected:
            if not hmac.compare_digest(supplied.encode(), expected.encode()):
                raise HTTPException(status_code=401, detail="login or access code required")
        elif request.cookies.get(COOKIE_NAME):
            # An expired login never silently becomes an anonymous session.
            raise HTTPException(status_code=401, detail="login required")
        principal = Principal(None)
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        require_csrf(request)
    return principal


def verify_credential(credential: str) -> dict:
    client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    if not client_id:
        raise HTTPException(status_code=503, detail="Google login is not configured")
    try:
        claims = id_token.verify_oauth2_token(credential, GoogleRequest(), audience=client_id)
    except TransportError:
        raise HTTPException(status_code=503, detail="Google verification unavailable") from None
    except (ValueError, GoogleAuthError):
        raise HTTPException(status_code=401, detail="invalid Google credential") from None
    if (not isinstance(claims, dict) or claims.get("aud") != client_id
            or claims.get("email_verified") is not True
            or not isinstance(claims.get("sub"), str) or not 0 < len(claims["sub"]) <= 255
            or not isinstance(claims.get("email"), str) or not 0 < len(claims["email"]) <= 320):
        raise HTTPException(status_code=401, detail="invalid Google credential")
    return claims


def _user_json(user: User) -> dict:
    return {"id": str(user.id), "email": user.email, "name": user.name, "picture": user.picture}


def _upsert_user(claims: dict) -> User:
    def save() -> User:
        with SessionLocal.begin() as db:
            user = db.scalar(select(User).where(User.google_sub == claims["sub"]))
            if user is None:
                user = User(google_sub=claims["sub"])
                db.add(user)
            user.email = claims["email"]
            user.name = claims.get("name")
            user.picture = claims.get("picture")
            db.flush()
            db.expunge(user)
            return user
    try:
        return save()
    except IntegrityError:
        # Concurrent first logins race on google_sub; retry the existing-account path.
        return save()


def _session_ttl() -> int:
    try:
        ttl = int(os.environ.get("AUTH_SESSION_TTL_SECONDS", ""))
        if ttl > 0:
            return ttl
    except ValueError:
        pass
    raise HTTPException(status_code=503, detail="session lifetime is not configured")


def _secure_cookie(request: Request) -> bool:
    # Only explicit local development can disable Secure, even if Host is spoofed elsewhere.
    return not (os.environ.get("AUTH_COOKIE_SECURE", "true").lower() == "false"
                and request.url.hostname in {"localhost", "127.0.0.1", "::1"})


class GoogleLogin(BaseModel):
    credential: str = Field(max_length=16384)


@router.post("/google", dependencies=[Depends(require_csrf)])
def google_login(body: GoogleLogin, request: Request, response: Response) -> dict:
    claims = verify_credential(body.credential)
    allowed = {s.strip().casefold() for s in os.environ.get("ALLOWED_EMAILS", "").split(",") if s.strip()}
    if claims["email"].casefold() not in allowed:
        raise HTTPException(status_code=403, detail="account is not allowed")
    ttl = _session_ttl()
    user = _upsert_user(claims)
    token = secrets.token_urlsafe(32)
    _redis_call("set", session_key(token), str(user.id), ex=ttl)
    previous = request.cookies.get(COOKIE_NAME)
    if previous:
        _redis_call("delete", session_key(previous))
    response.set_cookie(COOKIE_NAME, token, max_age=ttl, httponly=True,
                        secure=_secure_cookie(request), samesite="lax", path="/")
    response.headers["Cache-Control"] = "no-store"
    return {"user": _user_json(user)}


@router.get("/config")
def config() -> dict:
    """Public login settings for the web app. The OAuth client ID is not a secret, and serving it
    at runtime keeps backend/.env the only place it is configured (the web build is baked into
    the image). Null means Google login isn't set up, so the app shows only the access code."""
    return {"google_client_id": os.environ.get("GOOGLE_CLIENT_ID", "").strip() or None}


@router.get("/me")
def me(response: Response, user: User = Depends(require_user)) -> dict:
    response.headers["Cache-Control"] = "no-store"
    return {"user": _user_json(user)}


@router.post("/logout", status_code=204, dependencies=[Depends(require_csrf)])
def logout(request: Request) -> Response:
    token = request.cookies.get(COOKIE_NAME)
    if token:
        _redis_call("delete", session_key(token))
    response = Response(status_code=204, headers={"Cache-Control": "no-store"})
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True,
                           secure=_secure_cookie(request), samesite="lax")
    return response
