# travel-booking-agent

A natural-language agent that helps international students plan their arrival — flights, hotel, airport ride, and storage pickup — around their school move-in date.

## Structure

- `backend/` — Python 3.12, FastAPI, Google ADK agent, tools, SQLAlchemy
- `docs/decisions.md` — design decisions and why
- `web/` — React + TypeScript (Vite)

## Run backend

```bash
docker compose up -d          # Postgres + Redis
cd backend
cp .env.example .env
pip install -e ".[dev]"
alembic upgrade head          # create tables
pytest
uvicorn app.main:app --reload  # API on :8000
```

Talk to the agent without the web UI:

```bash
python scripts/chat.py            # terminal chat, shows tool calls
adk web app                       # ADK dev UI (pick "agent")
```
