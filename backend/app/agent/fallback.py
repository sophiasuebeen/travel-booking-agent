"""Answer with a backup model when the main model call fails.

Gemini calls sometimes hang until the server deadline (504) even after
retries, while a smaller model answers in about a second. ADK calls
on_model_error_callback with the failed request; returning an LlmResponse
replaces the error, so the conversation continues instead of failing.
"""
import logging
import os

from google.adk.agents.callback_context import CallbackContext
from google.adk.models import Gemini, LlmRequest, LlmResponse

log = logging.getLogger(__name__)

FALLBACK_MODEL = os.environ.get("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
_fallback = Gemini(model=FALLBACK_MODEL)


async def use_fallback_model(
    callback_context: CallbackContext, llm_request: LlmRequest, error: Exception
) -> LlmResponse | None:
    if llm_request.model == FALLBACK_MODEL:
        return None  # the fallback itself failed; let the error surface
    log.warning("model %s failed (%s); retrying with %s", llm_request.model, error, FALLBACK_MODEL)
    request = llm_request.model_copy(deep=True)
    request.model = FALLBACK_MODEL
    async for response in _fallback.generate_content_async(request, stream=False):
        return response
    return None
