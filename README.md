# travel-booking-agent

A natural-language agent that helps international students plan their arrival — flights, hotel, airport ride, and storage pickup — around their school move-in date.

## Structure

- `backend/` — Python 3.12 + FastAPI, tools and agent
- `web/` — React + TypeScript (Vite)

## Run backend

```bash
cd backend
cp .env.example .env
pip install -e ".[dev]"
uvicorn app.main:app --reload
```
