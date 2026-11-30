"""Prometheus metrics for Maggie Agent Hub."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from prometheus_client import Counter, Gauge, Histogram

# ---------------------------------------------------------------------------
# LLM pricing table (USD per 1M tokens)
# ---------------------------------------------------------------------------
PRICING: dict[str, tuple[float, float]] = {
    # (input_price, output_price) per 1M tokens
    "claude-opus-5-5": (4.0, 20.0),
    "claude-opus-5": (5.0, 25.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-4-5-20251001": (1.0, 5.0),
    "claude-haiku-5-5": (0.10, 0.50),  # prompts up to 100k tokens
    "claude-sonnet-4-5-20250929": (3.0, 15.0),
    "claude-sonnet-4-5-20250514": (3.0, 15.0),
    "claude-opus-4-20250514": (15.0, 75.0),
    # Fallback aliases
    "claude-3-5-haiku-latest": (1.0, 5.0),
    "claude-3-5-sonnet-latest": (3.0, 15.0),
    "claude-3-opus-latest": (15.0, 75.0),
}

DEFAULT_PRICING = (3.0, 15.0)  # Sonnet-level as safe default

# Prompt caching, as multiples of the input price: a 5-minute cache write costs 1.25x, a cache read 0.1x
CACHE_WRITE_MULTIPLIER = 1.25
CACHE_READ_MULTIPLIER = 0.1
# A 1-hour cache write costs 2x
CACHE_WRITE_1H_MULTIPLIER = 2.0
# Opus 5.5 and Sonnet 5.5 read from the cache at 0.05x their input price, not 0.1x
CACHE_READ_MULTIPLIER_BY_MODEL = {"claude-opus-5-5": 0.05, "claude-sonnet-5-5": 0.05}

# ---------------------------------------------------------------------------
# Counters
# ---------------------------------------------------------------------------
LLM_INPUT_TOKENS = Counter(
    "maggie_llm_input_tokens_total",
    "Total LLM input tokens consumed",
    ["model", "call_type"],
)

LLM_OUTPUT_TOKENS = Counter(
    "maggie_llm_output_tokens_total",
    "Total LLM output tokens consumed",
    ["model", "call_type"],
)

LLM_CACHE_CREATION_TOKENS = Counter(
    "maggie_llm_cache_creation_input_tokens_total",
    "Total LLM input tokens written to the prompt cache",
    ["model", "call_type"],
)

LLM_CACHE_READ_TOKENS = Counter(
    "maggie_llm_cache_read_input_tokens_total",
    "Total LLM input tokens read from the prompt cache",
    ["model", "call_type"],
)

LLM_COST_USD = Counter(
    "maggie_llm_cost_usd_total",
    "Estimated LLM cost in USD",
    ["model", "call_type"],
)

LLM_REQUESTS = Counter(
    "maggie_llm_requests_total",
    "Total LLM API requests",
    ["model", "call_type", "status"],
)

TOOL_CALLS = Counter(
    "maggie_tool_calls_total",
    "Total MCP/native tool calls",
    ["tool_name", "source"],
)

# ---------------------------------------------------------------------------
# Histograms
# ---------------------------------------------------------------------------
LLM_REQUEST_DURATION = Histogram(
    "maggie_llm_request_duration_seconds",
    "LLM API request duration in seconds",
    ["model", "call_type"],
    buckets=(0.5, 1, 2, 5, 10, 20, 30, 60),
)


ELEVENLABS_CREDITS = Counter(
    "maggie_elevenlabs_credits_total",
    "ElevenLabs credits consumed by speech synthesis (the character cost the API reports)",
    ["model"],
)

GRADIUM_CREDITS = Counter(
    "maggie_gradium_credits_total",
    "Gradium credits consumed by speech synthesis (one per character sent)",
)

TTS_FALLBACKS = Counter(
    "maggie_tts_fallbacks_total",
    "Sentences spoken by Edge because the chosen provider failed",
    ["provider", "reason"],
)

# ---------------------------------------------------------------------------
# Memory folder (MAG-195): an outage of the bucket must never look normal
# ---------------------------------------------------------------------------
MEMORY_SYNC_FAILURES = Counter(
    "maggie_memory_sync_failures_total",
    "Synchronisation passes of the memory folder that failed because the bucket did not answer",
    ["reason"],
)

MEMORY_SYNC_FILES = Counter(
    "maggie_memory_sync_files_total",
    "Files moved between the memory folder and the bucket",
    ["direction"],  # pulled | pushed | deleted | conflict
)

MEMORY_DEGRADED = Gauge(
    "maggie_memory_degraded",
    "1 while the memory bucket is unreachable and Maggie works from her local copy and index",
)

MEMORY_OUTBOX_PENDING = Gauge(
    "maggie_memory_outbox_pending",
    "Writes to the memory folder waiting for the bucket",
)

# ---------------------------------------------------------------------------
# Recall (MAG-16): what the memory costs the answer, so one that slows Maggie down shows
# ---------------------------------------------------------------------------
MEMORY_RECALL_SECONDS = Histogram(
    "maggie_memory_recall_seconds",
    "Time of the automatic recall (level 2) on the path of a turn or of the daily planning",
    ["source"],  # chat | proaction | planning
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 0.8, 1.5),
)

MEMORY_RECALL_OUTCOMES = Counter(
    "maggie_memory_recall_total",
    "Automatic recalls by outcome: recalled (something came back), empty (nothing passed the threshold), "
    "timeout (the turn went on without it), error",
    ["source", "outcome"],
)

MEMORY_RECALLED_CARTES = Histogram(
    "maggie_memory_recalled_cartes",
    "Cartes brought back by one automatic recall",
    buckets=(0, 1, 2, 3),
)

MEMORY_BLOCK_TOKENS = Histogram(
    "maggie_memory_block_tokens",
    "Estimated size (4 characters a token) of what memory adds to the prompt, by block",
    ["block"],  # profile | recalled
    buckets=(0, 50, 100, 250, 500, 1000, 2000, 3000, 5000),
)


def usage_kwargs(usage) -> dict[str, int]:
    """Token counts of an Anthropic response usage, as record_llm_usage keyword arguments."""

    def count(name: str) -> int:
        value = getattr(usage, name, 0)
        return value if isinstance(value, int) else 0

    one_hour = getattr(getattr(usage, "cache_creation", None), "ephemeral_1h_input_tokens", 0)
    return {
        "input_tokens": count("input_tokens"),
        "output_tokens": count("output_tokens"),
        "cache_creation_input_tokens": count("cache_creation_input_tokens"),
        "cache_creation_1h_input_tokens": one_hour if isinstance(one_hour, int) else 0,
        "cache_read_input_tokens": count("cache_read_input_tokens"),
    }


def cost_usd(
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_read_input_tokens: int = 0,
    cache_creation_input_tokens: int = 0,
    cache_creation_1h_input_tokens: int = 0,
) -> float:
    """What one call cost in dollars, at the `PRICING` of its model (the default one when it is not listed)."""
    input_price, output_price = PRICING.get(model, DEFAULT_PRICING)
    cache_read_multiplier = CACHE_READ_MULTIPLIER_BY_MODEL.get(model, CACHE_READ_MULTIPLIER)
    return (
        input_tokens * input_price
        + (cache_creation_input_tokens - cache_creation_1h_input_tokens) * input_price * CACHE_WRITE_MULTIPLIER
        + cache_creation_1h_input_tokens * input_price * CACHE_WRITE_1H_MULTIPLIER
        + cache_read_input_tokens * input_price * cache_read_multiplier
        + output_tokens * output_price
    ) / 1_000_000


# The usage of the turn being run, by model (MAG-1084): every call `record_llm_usage` counts adds to it, the checker's
# and the recall's included. None outside a turn: a call there is counted in the metrics alone.
_TURN_USAGE: ContextVar[dict | None] = ContextVar("turn_usage", default=None)


@contextmanager
def turn_usage(initial: dict | None = None) -> Iterator[dict]:
    """Count the model calls made inside as one turn's: `{model: {input, output, cacheRead, cacheWrite, costUsd}}`.

    `initial` is what earlier ticks of the same run already counted (the night, cut into ticks). The tasks started
    inside share the count: they copy the context, and with it the same dict.
    """
    usage = {model: dict(kept) for model, kept in (initial or {}).items()}
    token = _TURN_USAGE.set(usage)
    try:
        yield usage
    finally:
        try:
            _TURN_USAGE.reset(token)
        except ValueError:
            # Closed from another context (a streamed turn's generator finalised elsewhere): nothing to restore.
            _TURN_USAGE.set(None)


def current_turn_usage() -> dict | None:
    """The usage of the turn being run, by model; None outside a turn."""
    return _TURN_USAGE.get()


def record_llm_usage(
    model: str,
    call_type: str,
    input_tokens: int,
    output_tokens: int,
    duration_seconds: float,
    status: str = "success",
    cache_creation_input_tokens: int = 0,
    cache_read_input_tokens: int = 0,
    cache_creation_1h_input_tokens: int = 0,
) -> None:
    """Record metrics for a single LLM API call.

    `input_tokens` excludes the tokens read from or written to the prompt cache, as in the Anthropic usage.
    `cache_creation_1h_input_tokens` is the part of `cache_creation_input_tokens` written with a 1-hour TTL.
    """
    LLM_CACHE_CREATION_TOKENS.labels(model=model, call_type=call_type).inc(cache_creation_input_tokens)
    LLM_CACHE_READ_TOKENS.labels(model=model, call_type=call_type).inc(cache_read_input_tokens)
    LLM_INPUT_TOKENS.labels(model=model, call_type=call_type).inc(input_tokens)
    LLM_OUTPUT_TOKENS.labels(model=model, call_type=call_type).inc(output_tokens)
    LLM_REQUESTS.labels(model=model, call_type=call_type, status=status).inc()
    LLM_REQUEST_DURATION.labels(model=model, call_type=call_type).observe(duration_seconds)

    cost = cost_usd(
        model,
        input_tokens,
        output_tokens,
        cache_read_input_tokens,
        cache_creation_input_tokens,
        cache_creation_1h_input_tokens,
    )
    LLM_COST_USD.labels(model=model, call_type=call_type).inc(cost)

    usage = _TURN_USAGE.get()
    if usage is not None:
        kept = usage.setdefault(model, {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "costUsd": 0.0})
        kept["input"] += input_tokens
        kept["output"] += output_tokens
        kept["cacheRead"] += cache_read_input_tokens
        kept["cacheWrite"] += cache_creation_input_tokens
        kept["costUsd"] += cost
