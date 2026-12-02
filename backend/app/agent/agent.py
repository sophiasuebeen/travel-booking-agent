"""root_agent: ADK LlmAgent that plans the arrival using the trip tools."""
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.genai import types

from app.agent.fallback import use_fallback_model
from app.schools import SCHOOLS
from app.agent.tools import choose_flight, confirm_plan, find_flights, set_trip_details

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

INSTRUCTION_TEMPLATE = (Path(__file__).parent / "prompts" / "instruction.md").read_text()


CLIENT = "client"  # session state key; the web app sets it to "web"
LANG = "lang"  # session state key; "ko" or "en", picked in the web app
LANGUAGE_NAMES = {"ko": "Korean", "en": "English"}

WEB_CLIENT_NOTE = """
## Web app
The screen already shows flights, hotels, the ride and the final plan as cards with every detail.
Don't list options, itinerary lines or links in your reply. In two or three short sentences, say why
option 1 is first (from the tool's reason), mention any preferred-airline options, and ask the user
to pick a card or say its number.
"""


def instruction(ctx=None) -> str:
    """Built per turn so the model always knows today's date (otherwise it guesses past years)."""
    today = datetime.now(ZoneInfo("Asia/Seoul")).date()
    schools = ", ".join(f"{s.name} ({s.key}, airports {'/'.join(s.airports)})" for s in SCHOOLS.values())
    text = INSTRUCTION_TEMPLATE.replace("{today}", f"{today:%A, %Y-%m-%d}").replace("{schools}", schools)
    if ctx is not None and ctx.state.get(CLIENT) == "web":
        text += WEB_CLIENT_NOTE
    language = LANGUAGE_NAMES.get(ctx.state.get(LANG)) if ctx is not None else None
    if language:
        text += (
            f"\n## Language\nThe user chose {language} in the app. Reply in {language}, even if a "
            "message is in another language (form messages are always in English).\n"
        )
    return text


# gemini-3.5-flash: steady ~3s per call on Vertex. 3.8-flash was better at times but
# hung until a 504 under load. Failed calls fall back to a smaller model (fallback.py).
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")
# The agent mostly relays tool results, so deep reasoning isn't needed. LOW cut a
# typical call from ~7s to ~2s on gemini-3.8-flash. Set GEMINI_THINKING=default to skip.
THINKING = os.environ.get("GEMINI_THINKING", "LOW")
# Most calls finish in 2-8s, but some hang for 45s+. Cut a slow call and retry: a fresh
# attempt is usually fast. A timeout does trigger the retry (checked on 2026-12-02).
TIMEOUT_S = float(os.environ.get("GEMINI_TIMEOUT_S", "20"))
HTTP_OPTIONS = types.HttpOptions(
    timeout=int(TIMEOUT_S * 1000),
    retry_options=types.HttpRetryOptions(attempts=3, initial_delay=0.5, max_delay=2),
)

root_agent = LlmAgent(
    name="arrival",
    model=MODEL,
    description="Plans a student's arrival at a US campus around their dorm move-in date.",
    instruction=instruction,
    tools=[set_trip_details, find_flights, choose_flight, confirm_plan],
    on_model_error_callback=use_fallback_model,
    generate_content_config=types.GenerateContentConfig(
        http_options=HTTP_OPTIONS,
        thinking_config=None if THINKING == "default" else types.ThinkingConfig(thinking_level=THINKING),
    ),
)
