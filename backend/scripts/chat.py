"""Talk to the agent in the terminal. Shows tool calls so you can see what the model decided.

    python scripts/chat.py            # interactive
    python scripts/chat.py --demo     # scripted conversation
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google.adk.runners import Runner  # noqa: E402
from google.adk.sessions import InMemorySessionService  # noqa: E402
from google.genai import types  # noqa: E402

from app.agent.agent import root_agent  # noqa: E402

DEMO = [
    "Hi! I'm going back to NYU for spring semester. Flying out of Incheon.",
    "I can leave Seoul between Jan 15 and Jan 16, 2027. Move-in is Jan 18 from 10am. I have 2 big suitcases.",
    "I'll take option 1.",
    "The first hotel is fine.",
]


async def send(runner: Runner, session_id: str, text: str) -> None:
    print(f"\n\033[1myou:\033[0m {text}")
    message = types.Content(role="user", parts=[types.Part(text=text)])
    async for event in runner.run_async(user_id="cli", session_id=session_id, new_message=message):
        for call in event.get_function_calls():
            print(f"  \033[2m-> {call.name}({dict(call.args or {})})\033[0m")
        if event.is_final_response() and event.content and event.content.parts:
            reply = "".join(p.text or "" for p in event.content.parts)
            print(f"\033[1marrival:\033[0m {reply}")


async def main() -> None:
    sessions = InMemorySessionService()
    runner = Runner(agent=root_agent, app_name="arrival", session_service=sessions)
    session = await sessions.create_session(app_name="arrival", user_id="cli")

    if "--demo" in sys.argv:
        for text in DEMO:
            await send(runner, session.id, text)
        return
    while (text := input("\nyou> ").strip()) not in {"", "quit", "exit"}:
        await send(runner, session.id, text)


if __name__ == "__main__":
    asyncio.run(main())
