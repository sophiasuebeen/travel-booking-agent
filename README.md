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

## Operating cost model

Estimate monthly cost in USD before taxes, credits, and free-tier adjustments:

$$
\begin{aligned}
C_{\mathrm{month}} &= C_{\mathrm{fixed}} + C_{\mathrm{AI}} + P_{\mathrm{SerpApi}} + C_{\mathrm{other}} \\
C_{\mathrm{fixed}} &= H(r_{\mathrm{VM}} + r_{\mathrm{IPv4}}) + D r_{\mathrm{disk}} \\
C_{\mathrm{AI}} &= \sum_m \frac{T_{\mathrm{in},m}p_{\mathrm{in},m} + T_{\mathrm{out},m}p_{\mathrm{out},m}}{10^6}
\end{aligned}
$$

| Variable | Meaning |
|---|---|
| $H$ | Running hours per month; 730 is an average-month estimate, not a billing cap |
| $r_{\mathrm{VM}}, r_{\mathrm{IPv4}}$ | VM and attached public IPv4 prices in USD/hour |
| $D, r_{\mathrm{disk}}$ | Provisioned disk size in GB and price in USD/GB-month, retained for the whole month |
| $T_{\mathrm{in},m}, T_{\mathrm{out},m}$ | Total billable input and output tokens for model $m$, including all calls and billable reasoning |
| $p_{\mathrm{in},m}, p_{\mathrm{out},m}$ | USD per million tokens for model $m$ |
| $P_{\mathrm{SerpApi}}$ | Monthly subscription price of the selected search plan; not a per-request charge |
| $C_{\mathrm{other}}$ | Network egress, snapshots, logging, and any other separately billed resources |

This simplified model assumes ordinary uncached text requests within the standard context tier. Use separate rate terms for model-token cache discounts, long contexts, batch/flex usage, or other modalities. Include any billed retries and fallback calls under their actual model. Search caching does not remove Gemini token charges. Postgres and Redis run inside the VM; no separate managed database subscription is included.

### From weekly users to monthly usage

For $U_w$ users per week, let $t_{\mathrm{in}}$ and $t_{\mathrm{out}}$ be the total tokens consumed by one user's **entire planning journey**, across all model calls. For a single-model estimate:

$$
N = \frac{52}{12}U_w, \qquad C_{\mathrm{AI}} = N\frac{t_{\mathrm{in}}p_{\mathrm{in}} + t_{\mathrm{out}}p_{\mathrm{out}}}{10^6}
$$

Estimate successful external search requests separately:

$$
S \approx Nq(1-h), \qquad S \le Q_{\mathrm{selected\ plan}}
$$

Here $q$ is the number of search lookups per journey and $h$ is the fraction served by local fixtures or Redis instead of SerpApi. A seven-day flight search plus hotel lookups is roughly 8-9 lookups before repeat searches. The free plan has 250 searches/month; Starter is $25/month for 1,000. Use the selected plan's subscription price even when its full allowance is not used. These equations do not automatically upgrade a plan or imply pay-as-you-go overages. Provider quotas and throughput limits still apply.

### Example: one user per week

Rates checked on **2026-12-03** for the observed `us-central1` deployment: `e2-small`, a 20 GB standard persistent disk, one public IPv4 address, and Gemini 3.5 Flash on the global endpoint.

| Item | Assumption | Monthly estimate |
|---|---|---:|
| VM | $0.016752855/hour × 730 hours | $12.23 |
| Public IPv4 | $0.005/hour × 730 hours | $3.65 |
| Disk | 20 GB × $0.04/GB-month | $0.80 |
| Gemini | 4.33 users × (30,000 input × $1.50/M + 5,000 output/reasoning × $9.00/M) | $0.39 |
| SerpApi | Free plan, about 39 searches: 4.33 users × 9 lookups, no cache hits | $0.00 |
| **Total before other charges and adjustments** | | **$17.07/month** |

The token counts are illustrative assumptions, **not measured averages**. This example assumes no other development/test search usage and a free SerpApi subscription; the account's actual plan and GCP credits were not inspected. At an illustrative exchange rate of KRW 1,500/USD, the total is about **KRW 25,600/month**. Replace the exchange rate and token assumptions with actual usage for budgeting.

VM and attached-IP charges accrue even when nobody uses the app. Stopping the VM stops its compute charge, but retained disks and reserved IPs can remain billable; recalculate those items separately.

Sources: [Compute Engine VM rates](https://cloud.google.com/products/compute/pricing/general-purpose?hl=en), [public IPv4 rates](https://cloud.google.com/vpc/pricing), [disk rates](https://cloud.google.com/products/block-storage), [Vertex AI model rates](https://cloud.google.com/vertex-ai/generative-ai/pricing), [SerpApi plans](https://serpapi.com/pricing).

## Limits and next steps

- 39 campuses and Seoul departures; adding a school is a data entry in `app/schools.py`. Ride prices are formula estimates, not live quotes.
- Ranking is cost-first; comfort is handled by the nonstop budget, preferred airlines and a 6-hour layover cap rather than a learned preference.
- Sign-in is invite-only (an email allowlist) while the Google app is in testing.
- Next: a custom domain, the departure trip (move-out), a "money saved" view, and porting the agent to on-device Apple Foundation Models (the tools already return short, small-context results).
