# Google login backend integration

The backend landed on `feat/google-login`; the web app is connected on top of it (see "Web app" below).

## Setup

1. In Google Auth Platform, configure app branding and create an OAuth client of type **Web application**.
2. Add `http://localhost` and `http://localhost:5173` as Authorized JavaScript origins. Add the exact HTTPS production origin once selected. If developing through `127.0.0.1`, register that origin separately as well.
3. Use the GIS JavaScript callback/button flow. No Authorized redirect URI or client secret is required for this flow.
4. Put `GOOGLE_CLIENT_ID`, `ALLOWED_EMAILS`, a chosen positive `AUTH_SESSION_TTL_SECONDS`, `AUTH_COOKIE_SECURE`, and `CORS_ORIGINS` in `backend/.env`. Redis uses the existing `REDIS_URL`. Empty `ALLOWED_EMAILS` blocks all Google logins; a missing client ID or lifetime returns 503. Keep `APP_ACCESS_CODE` during this rollout.
5. Install backend dependencies with `pip install -e ".[dev]"`, then run `alembic upgrade head` from `backend/`. Restart the backend after configuration changes. Never point migration smoke tests at a shared development/production database.

Google reference: [Setup](https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid), [ID token verification](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token).

## HTTP contract

| Request | Success | Authentication errors |
| --- | --- | --- |
| `POST /api/auth/google`, JSON `{credential: string}` | 200 `{user: {id, email, name, picture}}`, session cookie | 401 invalid/unverified token; 403 email not allowed |
| `GET /api/auth/config` | 200 `{google_client_id: string \| null}`; public, null when login isn't configured | None |
| `GET /api/auth/me` | 200 `{user: {id, email, name, picture}}` | 401 missing/expired session |
| `POST /api/auth/logout` | 204, revoke session and clear cookie; safe to repeat | No login required |
| `GET /api/plans` | 200 array using the existing individual-plan response shape; confirmed plans only | 401 missing/expired session |
| `POST /api/chat` | Existing response shape, including session ID | Login or legacy access code; other users' conversation IDs return 404 |
| `GET /api/plans/{id}` | Existing response shape | Login or legacy access code; out-of-scope IDs return 404 |
| `POST /api/plans/{id}/confirm` | Existing response shape | Login or legacy access code; out-of-scope IDs return 404 |

`user.id` is an Arrival UUID, not Google's subject. `name` and `picture` may be null. Invalid request bodies return FastAPI's 422. State-changing requests can additionally return 403 for CSRF; auth storage/configuration or Google verification network failures return 503. The public calendar endpoint is intentionally unchanged; see decisions.md.

## Frontend handoff

- Send the GIS `credential` unchanged in a JSON POST. Do not use an OAuth access token in its place.
- Prefer relative `/api` paths and the existing Vite API proxy. For a direct cross-origin API request, use `credentials: 'include'`, and configure the exact frontend origin in `CORS_ORIGINS`. A Lax cookie still requires same-site deployment; unrelated frontend/backend domains need a same-origin proxy or a separate reviewed cookie design.
- For all POSTs, send `X-Requested-With: XMLHttpRequest`. A browser-generated Origin must also be allowed. Existing browser access-code requests remain supported with an allowed Origin.
- The browser manages the HttpOnly cookie. Do not store login tokens in localStorage or manually construct Cookie headers.
- Use `/api/auth/me` on startup. On 401, show login. On 403 from login, explain that this account is not yet invited. On 503, show a retry/configuration failure rather than a login-success state.
- After login/logout or switching accounts, clear the current conversation ID and account-specific UI state. Read saved trips from `/api/plans`; localStorage plan IDs do not transfer ownership.
- Login takes precedence over `X-Access-Code` when both are present. Code-only callers can only access unowned legacy data. `/api/auth/me` and the new `/api/plans` always require a login.

Example:

```javascript
const response = await fetch('/api/auth/google', {
  method: 'POST',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    'X-Requested-With': 'XMLHttpRequest',
  },
  body: JSON.stringify({ credential: googleResponse.credential }),
});
```

## Verification boundaries

Google verification is mocked in pytest; no Google account, key or live Google request is required. Redis sessions use a deterministic in-memory fake in these tests, including expiration and outages. Alembic upgrade/check/downgrade is tested on a throwaway SQLite database, preserving legacy rows and an ADK-like table. A production Google callback, real Redis persistence, PostgreSQL migration and browser cookie flow still require deployment-environment checks.

## Web app

- `GET /api/auth/config` gives the web app the OAuth client ID at runtime, so `backend/.env` stays the only place it is set (the web build is baked into the Docker image).
- The app loads Google Identity Services only when the sign-in dialog opens, renders Google's own button (callback/popup mode, no One Tap, no auto-select) and posts the credential unchanged.
- On start it calls `/api/auth/me`. The nav shows "Sign in" or the account (photo or initial) with a sign-out menu. Sign-out calls `/api/auth/logout` and turns off GIS auto-select.
- Signing in, out or as another account starts a fresh conversation and clears the plan on screen. A chat message stopped by a 401 is sent again after sign-in.
- 401 opens the sign-in dialog (it also takes the legacy access code); 403 on login says the account isn't invited; 503 says sign-in is temporarily unavailable; a 401 from `/api/plans` says the session expired.
- "My trips" reads `/api/plans` when signed in. Signed out, it keeps the old browser list of plan ids (access-code flow); those ids never move to an account.
- Checked in a browser with a fake GIS script and mocked API, and against the real backend for config, logout and the CSRF header through the Vite proxy. A real Google sign-in needs `GOOGLE_CLIENT_ID`, `ALLOWED_EMAILS`, `AUTH_SESSION_TTL_SECONDS` and the migration.
