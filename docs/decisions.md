# Design decisions

One line per decision: what we chose and why.

## Architecture

- **The LLM never does math.** Filtering, ranking, time zones and cost totals live in plain Python functions with tests. The LLM only talks, fills missing trip details, picks tools and explains results.
- **One agent, no sub-agents.** A single Google ADK `LlmAgent`. The flow is linear, so multiple agents would add debugging cost without benefit. The pure tools (`search_flights`, `search_hotels`, `estimate_ride`) sit behind four stage tools the agent calls.
- **Tools return short summaries.** At most 3 candidates, one line each, to keep the model context small.
- **Tools don't depend on ADK.** ADK code stays in `app/agent/`; tools can be tested without an LLM.
- **Four stage tools for the agent.** `set_trip_details -> find_flights -> choose_flight -> confirm_plan`. Each validates its input, refuses to run out of order and returns errors as messages the model can explain to the user.
- **Hotel nights are priced from a real search.** Before a flight is picked, hotel nights are priced at the median rate for the night before move-in. Candidates have different night counts, so a made-up rate could flip the ranking.
- **Preferred airlines get their own options.** Korean students often pay more to fly Korean Air or Air Premia. The agent asks once; we keep the cost-ranked top 3 and add the best flight of each preferred airline with its extra cost versus option 1, instead of re-ranking. Airline names are matched in code ("대한항공" = "KE" = "Korean Air").
- **Nonstop budget changes the order, never the price shown.** The agent asks how much more the student would pay for nonstop. Connecting flights are ranked by `score = total + that budget`, but every option still shows its real total, and option 1's reason says how much more it costs than the cheapest one.
- **Ask for the move-in date, not a departure window.** The 7 departure days ending on move-in day are the default, computed in code (`app/trip_dates.py`) and served to the web form through `/api/departure-range`, so the form and the agent use one rule. The user can change the range in the calendar or in chat.
- **A short form first, chat after.** School, move-in date (calendar), departure range, suitcases, preferred airlines and nonstop budget are faster to pick than to type. The form still goes through the agent: it sends a structured `[trip form]` line while the chat shows a readable summary, so follow-ups ("only from Jan 15") work in chat.
- **Eleven schools as data, not "any school".** Each school is a record: campus coordinates (OpenStreetMap), the airports to search and the campus time zone. Arbitrary schools would need geocoding and airport choice that we can't verify (e.g. rural campuses hours from a big airport), so we support popular campuses for Korean students and check each with a real search.
- **Airport time and campus time are kept separate.** Arrival times are in the airport's zone and the move-in deadline in the campus zone. Purdue shows why: O'Hare is on Central time, the campus on Eastern, an hour apart.
- **Measured routes where we have them, a formula elsewhere.** Manhattan airport rides use measured times; other campuses use straight-line distance x detour with a speed by trip length. Rides over 80 km are flagged as long transfers with a shuttle-bus hint.
- **Savings are explained by their source.** A pricier ticket can win on fewer hotel nights or on a cheaper airport ride (Purdue via Indianapolis instead of Chicago), and the reason says which.
- **No university logos in the repo.** Logos are trademarks; schools have a `logo_url` slot and the UI shows an initials badge until a permitted image is set.
- **Layovers over 6 hours are hidden by default.** The cheapest-total flight in real data had a 15h38m layover; the user can relax the cap.
- **Backup model on failure.** `gemini-3.5-flash` is the main model; if a call fails (e.g. a 504 after retries), ADK's `on_model_error_callback` answers with `gemini-3.5-flash-lite` instead, and if both fail the API returns 503 rather than 500. `gemini-3.8-flash` was faster at times but hung until 504 under load.
- **Gemini on Vertex AI, `global` location.** We moved from an AI Studio key to Vertex AI: no API key to manage (ADC locally, a service account on the VM), and Flash models answer reliably where the free AI Studio tier returned 503. Newer Gemini models are only served from `global`. The code default stays Flash-Lite for AI Studio users; `.env` sets `gemini-3.8-flash`.

## Data and storage

- **Postgres for what must last, Redis for what can expire.** Sessions, trips, searches and plans go to Postgres (SQLAlchemy). SerpApi responses are cached in Redis with a 6-hour TTL to protect the 250/month free quota.
- **No Amadeus.** The self-service API shut down in July 2026.
- **Ride prices are estimated, not fetched.** Uber's price API needs approval and forbids price comparison, so we use a fare formula and always show a range.
- **No booking.** We hand off to seller links. Real booking needs payments, PCI compliance and refund handling.
- **ADK sessions in Postgres.** `DatabaseSessionService` keeps conversations across server restarts and lets several app instances share them.
- **Cache and DB failures never fail a search.** Redis down means no cache; a failed search log is a warning. `/health` reports the service as degraded, not down.
- **Alembic manages only our tables.** `trips`, `searches` and `plans` are migrated by Alembic; ADK's session tables live in the same database but are created by ADK, so autogenerate filters them out.
- **JSONB for flight, hotel and ride snapshots in `plans`.** A plan is a frozen snapshot of what the user saw; prices change, so we store the values rather than re-query.
- **`searches` logs every SerpApi call with a cache-hit flag** so we can see how much of the 250/month quota is left.

## Deployment

- **GCP VM + docker compose.** App, Postgres and Redis run the same way locally and on the VM. One image holds the built web app and the API, and runs migrations on start.
- **No keys on the server for Google.** The VM runs as a service account that only has `Vertex AI User`; the only secret in the VM's `.env` is the SerpApi key.
- **Shared access code retained during the account rollout.** Chat and individual plan endpoints accept either a Google login session or the existing `X-Access-Code`. Code-only callers remain in the unowned legacy scope; a logged-in user always stays in their own scope, even when a code is also supplied. The prior local-development bypass when `APP_ACCESS_CODE` is empty remains. `/health` stays open.
- **Postgres has no published port in production.** Only the app container can reach it.
- **HTTPS through Tailscale Funnel.** Google sign-in only accepts HTTPS origins with a host name (or localhost), and the VM had only an IP. Funnel gives the VM a stable `*.ts.net` HTTPS address with a managed certificate and no open inbound port, so the VM's public port 80 firewall rule is now disabled. A custom domain (Cloudflare Tunnel or Cloud Run) can replace it later without code changes; users would sign in once more because cookies are per host.
- **Fast, bounded LLM calls.** Thinking level LOW (~7s -> ~2s per call), and each call times out after 20s and is retried, because some calls hung for 45s+ while a retry returned in seconds.

## Saved trips and calendar

- **Plans are drafts until the user confirms.** The agent saves every finished plan as `draft`; the web app's confirm button (`POST /api/plans/{id}/confirm`) marks it `confirmed`. "My trips" reads the account's confirmed plans from `GET /api/plans` when signed in; without an account (access-code flow) it lists plan ids kept in the browser's localStorage.
- **Calendar export as .ics, no Google or Apple OAuth.** `GET /api/plans/{id}/calendar.ics` returns the flight, airport ride, hotel stay (all-day) and move-in, in UTC, with reminders 3 hours before departure and a day before move-in. It needs no access code: calendar apps open the URL directly and can't send headers, the plan id is an unguessable UUID, and the file spends no API quota. Google Calendar gets a one-event "add" link for the flight.


## Google login and ownership

- **GIS ID tokens, not redirects.** The frontend posts `{credential}` to `/api/auth/google`. `google-auth` verifies the Google signature, issuer, configured audience and expiration; the backend additionally requires `email_verified` to be boolean true. No Google client secret, Calendar scope or refresh token is used.
- **Google `sub` is the account identity.** A unique constraint prevents duplicate accounts, including concurrent first logins. Email, display name and picture are refreshed on subsequent logins. A comma-separated `ALLOWED_EMAILS` list gates every login; an empty list denies all logins. Changing the list does not revoke already-issued sessions; logout/expiry does.
- **Opaque, fixed-lifetime sessions in Redis.** The browser holds only a random 256-bit token in the host-only `arrival_session` cookie (`HttpOnly`, `SameSite=Lax`, `Path=/`). Redis keys contain a SHA-256 hash of the token and expire after `AUTH_SESSION_TTL_SECONDS`. No sliding renewal is implemented. The lifetime is required configuration because its product policy is still open in PLAN.md. Relogin rotates the current session; logout deletes it. Redis failure is 503, never an authentication bypass.
- **Secure cookies by default.** `AUTH_COOKIE_SECURE=false` is honored only on localhost/loopback for local HTTP development. Set true in production and serve the application over HTTPS. Use a single public origin for frontend and `/api` where possible; these Lax cookies are not a cross-site-cookie design.
- **CSRF on every state-changing API.** An Origin must exactly match a configured `CORS_ORIGINS` entry. Requests without Origin must send `X-Requested-With: XMLHttpRequest`. A bad or `null` Origin is rejected even if the custom header is present. The check includes login/logout, chat and plan confirmation. Browser CORS permits credentials only for explicit origins.
- **Own the authorization map, not ADK's schema.** `conversation_sessions` records nullable user ownership by ADK session ID, while ADK's existing `user_id` receives the Arrival user UUID (or legacy `web`). Alembic does not alter ADK-managed tables. New plans copy ownership from their conversation when saved; existing plans remain null. A login never adopts a legacy conversation or plan.
- **Return 404 across ownership boundaries.** Users can only read/confirm their own plans or resume their own conversations. The shared code cannot grant access to owned data. `/api/plans` requires a login and returns only that user's confirmed plans, newest first. Legacy unknown conversation IDs still start a new anonymous conversation for compatibility; authenticated unknown IDs return 404.

## Calendar authentication follow-up (not implemented)

- **Keep `/api/plans/{id}/calendar.ics` unchanged in this rollout.** It still accepts unauthenticated requests, including for account-owned plans. Knowledge of that URL still grants calendar access; Google login does not make it private.
- **Option A: authenticated download.** Verify the login and plan owner, return 404 for other users, then download an ICS file from the browser. This is simple for a one-time import, but external calendar clients cannot rely on the browser's session cookie.
- **Option B: revocable calendar-only link.** Issue an independent, high-entropy token scoped to one calendar/plan, store only its hash, and support revocation/rotation (and a separately chosen expiration policy). Never reuse the login token or plan ID as authorization. This supports external calendar clients but anyone holding the link can read that export until revoked/expired.
- **Decision pending.** Choose authenticated downloads for one-time imports or dedicated links for external subscriptions before changing this endpoint; retain the existing frontend/calendar contract meanwhile.
