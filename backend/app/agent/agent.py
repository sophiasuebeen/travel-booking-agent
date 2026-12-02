"""root_agent: ADK LlmAgent that plans the arrival using the trip tools."""
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from google.adk.agents import LlmAgent

from app.agent.tools import choose_flight, confirm_plan, find_flights, set_trip_details

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

INSTRUCTION_TEMPLATE = (Path(__file__).parent / "prompts" / "instruction.md").read_text()


def instruction(_ctx=None) -> str:
    """Built per turn so the model always knows today's date (otherwise it guesses past years)."""
    today = datetime.now(ZoneInfo("Asia/Seoul")).date()
    return INSTRUCTION_TEMPLATE.replace("{today}", f"{today:%A, %Y-%m-%d}")
# Flash-lite by default: on the free tier the larger Flash models often return 503 under load.
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

root_agent = LlmAgent(
    name="arrival",
    model=MODEL,
    description="Plans a student's arrival in New York around their dorm move-in date.",
    instruction=instruction,
    tools=[set_trip_details, find_flights, choose_flight, confirm_plan],
)
