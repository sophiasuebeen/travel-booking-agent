"""root_agent: ADK LlmAgent that plans the arrival using the trip tools."""
import os
from pathlib import Path

from dotenv import load_dotenv
from google.adk.agents import LlmAgent

from app.agent.tools import choose_flight, confirm_plan, find_flights, set_trip_details

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

INSTRUCTION = (Path(__file__).parent / "prompts" / "instruction.md").read_text()
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")

root_agent = LlmAgent(
    name="arrival",
    model=MODEL,
    description="Plans a student's arrival in New York around their dorm move-in date.",
    instruction=INSTRUCTION,
    tools=[set_trip_details, find_flights, choose_flight, confirm_plan],
)
