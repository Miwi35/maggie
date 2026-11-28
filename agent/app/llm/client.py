"""Where the agent gets its LLM client — the real one, or the scripted fake (MAG-95).

Called by `app/container.py` only — everything else reads `container.llm_client`. So `LLM_PROVIDER` is
the single switch: nothing else in the agent knows there is a fake, and no
caller takes an e2e-only branch.
"""

import logging

import anthropic

from app.config import settings
from app.domain.user.timezone import is_technical_account
from app.providers.fake_llm import FakeAnthropicClient

logger = logging.getLogger(__name__)

FAKE = "fake"


def llm_configured() -> bool:
    """Whether a model can be reached at all. The fake needs no key."""
    return settings.llm_provider == FAKE or bool(settings.anthropic_api_key)


def create_llm_client():
    """The client the agent talks to: the scripted fake under e2e, Anthropic otherwise.

    Only two providers exist, and `Settings` has already refused anything else —
    so "not fake" really does mean Anthropic here.
    """
    if settings.llm_provider == FAKE:
        logger.info("LLM_PROVIDER=fake — answers come from the scenario fixtures, not from Claude")
        return FakeAnthropicClient()
    return anthropic.AsyncAnthropic(
        api_key=settings.anthropic_api_key,
        # The SDK's own Timeout: from 0.84 it ships httpx2 and refuses an `httpx.Timeout`.
        timeout=anthropic.Timeout(settings.llm_timeout_seconds, connect=5.0),
    )


_technical_client: FakeAnthropicClient | None = None


async def client_for(user_id: str, default):
    """The client for this user's call: the scripted fake for a technical account, `default` for anyone else.

    The automatic tests of production (smoke, recette) never spend the model's credit (MAG-732).
    Works without an API key, since the fake needs none.
    """
    if not await is_technical_account(user_id):
        return default
    if isinstance(default, FakeAnthropicClient):
        return default
    global _technical_client
    if _technical_client is None:
        _technical_client = FakeAnthropicClient()
    return _technical_client
