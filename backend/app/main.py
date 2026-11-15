"""FastAPI entrypoint. /api/chat → Orchestrator."""
from fastapi import FastAPI

app = FastAPI(title="travel-booking-agent")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
