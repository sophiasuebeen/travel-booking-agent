# arrival

**English** | [한국어](README.ko.md)

An AI agent that plans an international student's arrival at a US campus around their **dorm move-in date**: flight, hotel nights before move-in, and the airport ride, compared by **total cost** instead of ticket price.

> A ticket that is $510 more can be $102 cheaper overall if it lands the morning of move-in and you skip five hotel nights. Flight search sites don't show that; this agent does.

![Landing page](docs/images/landing-en.jpg)

## The problem

Students flying Seoul → the US plan around dates the school sets: move-in day, move-in hours, storage pickup. Flight sites optimize the ticket, not the gap between landing and move-in. Students end up stitching together flights, hotels and rides by hand.

## What it does

1. Asks for the school and move-in date (a short step-by-step form, or plain chat in English or Korean). Departure dates default to the 7 days ending on move-in day; suitcases, preferred airlines and a nonstop budget are optional.
2. Searches real flights (Google Flights via SerpApi) for every day in the range, drops anything that misses move-in, and ranks by **flight + hotel nights + ride**.
3. Shows the best flight on each preferred airline (e.g. Korean Air, Air Premia) next to the top picks, with its extra cost.

![Flight options ranked by total cost](docs/images/flights.png)

4. Finds hotels within walking distance of school and estimates the airport ride as a range (and suggests the airport shuttle when campus is far from the airport).
5. Returns an itinerary with the total and hands off to the seller links. It never books or takes payment.

![Arrival plan](docs/images/plan.png)

6. A confirmed plan goes to **My trips**, with an Apple Calendar file (flight, ride, hotel, move-in, with reminders) or a Google Calendar link.
7. **Sign in with Google** to keep trips in your account across devices. The earlier shared access code still works.

| My trips | Sign in |
|---|---|
| ![My trips](docs/images/my-trips.png) | ![Sign-in dialog](docs/images/sign-in.png) |

## How it works

```
Browser (React)
   │  /api/*  (HttpOnly session cookie, or X-Access-Code)
   ▼
FastAPI ── ADK Runner ── LlmAgent (Gemini on Vertex AI)
   │                         │ calls stage tools
   │                         ▼
   │       set_trip_details → find_flights → choose_flight → confirm_plan
   │                         │ pure, tested Python
   │                         ▼
   │       search_flights · search_hotels · estimate_ride
   │                         │
   │                 SerpApi (cached in Redis, 6h)
   ▼
PostgreSQL: users · ADK sessions · trips · searches (quota log) · plans
Redis: search cache · login sessions (hashed tokens)
```

**The LLM never does math.** It talks, fills in missing details, picks the next tool and explains results. Filtering, time zones, ranking, totals and even the one-line reasons ("$510 more ticket, 5 fewer hotel nights, $102 less overall") are computed in Python and covered by tests. The model only repeats them.

**Login keeps tokens out of JavaScript.** The browser gets Google's ID token from Google Identity Services and posts it once to `/api/auth/google`. The server verifies it, checks an email allowlist, and sets an HttpOnly, SameSite=Lax session cookie; only a hash of the token is stored in Redis. POSTs must come from an allowed origin or carry `X-Requested-With`. Plans and conversations belong to the signed-in account.

More in [docs/decisions.md](docs/decisions.md) and [docs/google-login-backend.md](docs/google-login-backend.md).

## Stack

| Layer | Choice |
|---|---|
| Agent | Google ADK (`LlmAgent`, `Runner`, `DatabaseSessionService`) |
| Model | Gemini 3.5 Flash on Vertex AI (`global`), low thinking, 20s timeout with retry, Flash-Lite as backup |
| API | FastAPI |
| Auth | Google Identity Services + server-side sessions in Redis |
| Data | PostgreSQL + SQLAlchemy 2 + Alembic, Redis |
| Web | React + TypeScript (Vite), English and Korean |
| Deploy | One Docker image on a GCP Compute Engine VM with docker compose; HTTPS through Tailscale Funnel |
| Tests | pytest (176 tests): tools, ranking, agent tools without an LLM, cache, DB, auth, API |

## Run locally

```bash
docker compose up -d                 # Postgres + Redis
cd backend
cp .env.example .env                 # fill SERPAPI_API_KEY and GOOGLE_CLOUD_PROJECT
gcloud auth application-default login
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/pytest
.venv/bin/uvicorn app.main:app --reload   # API on :8000

cd ../web && npm install && npm run dev   # UI on http://localhost:5173
```

Google sign-in is optional locally. To turn it on, create a Web OAuth client with `http://localhost` and `http://localhost:5173` as JavaScript origins, then set `GOOGLE_CLIENT_ID`, `ALLOWED_EMAILS` and `AUTH_SESSION_TTL_SECONDS` in `backend/.env` (see [docs/google-login-backend.md](docs/google-login-backend.md)).

Without the web UI:

```bash
python scripts/chat.py      # terminal chat that prints every tool call
adk web app                 # ADK dev UI (pick "agent")
```

`USE_FIXTURES` controls SerpApi: `1` saved responses only, `auto` saved when available and real search otherwise, `0` always real. Tests always use saved fixtures.

## Deploy (GCP VM)

```bash
# On the VM, with backend/.env and .env (POSTGRES_PASSWORD)
docker compose -f docker-compose.prod.yml up -d --build   # runs migrations on start
sudo tailscale funnel --bg 80                              # public HTTPS URL for the app
```

- The VM's service account has only `roles/aiplatform.user`, so there is no Google key on the server.
- Postgres and Redis are not exposed outside the compose network, and the VM's public port 80 is closed: traffic arrives only through the Funnel's HTTPS address.
- In production set `AUTH_COOKIE_SECURE=true` and `CORS_ORIGINS` to the HTTPS address, and add that address to the OAuth client's JavaScript origins.

## Limits and next steps

- 39 campuses and Seoul departures; adding a school is a data entry in `app/schools.py`. Ride prices are formula estimates, not live quotes.
- Ranking is cost-first; comfort is handled by the nonstop budget, preferred airlines and a 6-hour layover cap rather than a learned preference.
- Sign-in is invite-only (an email allowlist) while the Google app is in testing.
- Next: a custom domain, the departure trip (move-out), a "money saved" view, and porting the agent to on-device Apple Foundation Models (the tools already return short, small-context results).
