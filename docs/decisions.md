# Design decisions

One line per decision: what we chose and why.

## Architecture

- **The LLM never does math.** Filtering, ranking, time zones and cost totals live in plain Python functions with tests. The LLM only talks, fills missing trip details, picks tools and explains results.
- **One agent, three tools.** A single Google ADK `LlmAgent` with `search_flights`, `search_hotels` and `estimate_ride`. The flow is linear, so multiple agents would add debugging cost without benefit.
- **Tools return short summaries.** At most 3 candidates, one line each, to keep the model context small.
- **Tools don't depend on ADK.** ADK code stays in `app/agent/`; tools can be tested without an LLM.

## Data and storage

- **Postgres for what must last, Redis for what can expire.** Sessions, trips, searches and plans go to Postgres (SQLAlchemy). SerpApi responses are cached in Redis with a 6-hour TTL to protect the 250/month free quota.
- **No Amadeus.** The self-service API shut down in July 2026.
- **Ride prices are estimated, not fetched.** Uber's price API needs approval and forbids price comparison, so we use a fare formula and always show a range.
- **No booking.** We hand off to seller links. Real booking needs payments, PCI compliance and refund handling.

## Deployment

- **GCP VM + docker compose.** App, Postgres and Redis run the same way locally and on the VM.
