# Design decisions

One line per decision: what we chose and why.

## Architecture

- **The LLM never does math.** Filtering, ranking, time zones and cost totals live in plain Python functions with tests. The LLM only talks, fills missing trip details, picks tools and explains results.
- **One agent, three tools.** A single Google ADK `LlmAgent` with `search_flights`, `search_hotels` and `estimate_ride`. The flow is linear, so multiple agents would add debugging cost without benefit.
- **Tools return short summaries.** At most 3 candidates, one line each, to keep the model context small.
- **Tools don't depend on ADK.** ADK code stays in `app/agent/`; tools can be tested without an LLM.
- **Four stage tools for the agent.** `set_trip_details -> find_flights -> choose_flight -> confirm_plan`. Each validates its input, refuses to run out of order and returns errors as messages the model can explain to the user.
- **Hotel nights are priced from a real search.** Before a flight is picked, hotel nights are priced at the median rate for the night before move-in. Candidates have different night counts, so a made-up rate could flip the ranking.
- **Preferred airlines get their own options.** Korean students often pay more to fly Korean Air or Air Premia. The agent asks once; we keep the cost-ranked top 3 and add the best flight of each preferred airline with its extra cost versus option 1, instead of re-ranking. Airline names are matched in code ("대한항공" = "KE" = "Korean Air").
- **Nonstop budget changes the order, never the price shown.** The agent asks how much more the student would pay for nonstop. Connecting flights are ranked by `score = total + that budget`, but every option still shows its real total, and option 1's reason says how much more it costs than the cheapest one.
- **Layovers over 6 hours are hidden by default.** The cheapest-total flight in real data had a 15h38m layover; the user can relax the cap.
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

- **GCP VM + docker compose.** App, Postgres and Redis run the same way locally and on the VM.
