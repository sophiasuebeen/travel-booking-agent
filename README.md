# arrival

An AI agent that plans an international student's arrival at a US campus around their **dorm move-in date**: flight, hotel nights before move-in, and the airport ride, compared by **total cost** instead of ticket price.

> A ticket that is $510 more can be $102 cheaper overall if it lands the morning of move-in and you skip five hotel nights. Flight search sites don't show that; this agent does.

![Flight options](docs/images/flights.png)

## The problem

Students flying Seoul → the US plan around dates the school sets: move-in day, move-in hours, storage pickup. Flight sites optimize the ticket, not the gap between landing and move-in. Students end up stitching together flights, hotels and rides by hand.

## What it does

1. Asks for the school and move-in date (a short form with calendars, or plain chat). Departure dates default to the 7 days ending on move-in day and can be changed; suitcases, preferred airlines and a nonstop budget are optional.
2. Searches real flights (Google Flights via SerpApi) for every day in the range, drops anything that misses move-in, and ranks by **flight + hotel nights + ride**.
3. Shows the best flight on each preferred airline (e.g. Korean Air, Air Premia) next to the top picks, with its extra cost.
4. Finds hotels within walking distance of school and estimates the airport ride as a range.
5. Returns an itinerary with the total and hands off to the seller links. It never books or takes payment.

![Arrival plan](docs/images/plan.png)

## How it works

```
Browser (React)
   │  POST /api/chat  (X-Access-Code)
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
PostgreSQL: ADK sessions · trips · searches (quota log) · plans
```

**The LLM never does math.** It talks, fills in missing details, picks the next tool and explains results. Filtering, time zones, ranking, totals and even the one-line reasons ("$510 more ticket, 5 fewer hotel nights, $102 less overall") are computed in Python and covered by tests. The model only repeats them.

More in [docs/decisions.md](docs/decisions.md).

## Stack

| Layer | Choice |
|---|---|
| Agent | Google ADK (`LlmAgent`, `Runner`, `DatabaseSessionService`) |
| Model | Gemini 3.5 Flash on Vertex AI (`global`), low thinking, 20s timeout with retry, Flash-Lite as backup |
| API | FastAPI |
| Data | PostgreSQL + SQLAlchemy 2 + Alembic, Redis |
| Web | React + TypeScript (Vite) |
| Deploy | One Docker image on a GCP Compute Engine VM with docker compose; service account for Vertex AI |
| Tests | pytest (125 tests): tools, ranking, agent tools without an LLM, cache, DB, API |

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

cd ../web && npm install && npm run dev   # UI on :5173
```

Without the web UI:

```bash
python scripts/chat.py      # terminal chat that prints every tool call
adk web app                 # ADK dev UI (pick "agent")
```

`USE_FIXTURES` controls SerpApi: `1` saved responses only, `auto` saved when available and real search otherwise, `0` always real. Tests always use saved fixtures.

## Deploy (GCP VM)

```bash
# On the VM, with backend/.env (SerpApi key, project, APP_ACCESS_CODE) and .env (POSTGRES_PASSWORD)
docker compose -f docker-compose.prod.yml up -d --build
```

The VM's service account has only `roles/aiplatform.user`, so there is no Google key on the server. Postgres is not exposed outside the compose network.

## Limits and next steps

- 11 campuses (NYU, Columbia, BU, Harvard, MIT, UCLA, USC, UC Berkeley, UW, UIUC, Purdue) and Seoul departures; adding a school is a data entry in `app/schools.py`. Ride prices are formula estimates, not live quotes.
- Ranking is cost-first; comfort is handled by the nonstop budget, preferred airlines and a 6-hour layover cap rather than a learned preference.
- Next: departure trip (move-out), more schools, HTTPS and accounts instead of a shared code, and porting the agent to on-device Apple Foundation Models (the tools already return short, small-context results).
