"""Centralized LLM factory. All modules should import LLM instances from here."""
import httpx
from functools import lru_cache
from langchain_openai import ChatOpenAI
from app.core.config import settings
from app.core.logging import logger

_http_client = httpx.AsyncClient(
    http2=True,
    limits=httpx.Limits(max_keepalive_connections=20, max_connections=50),
    timeout=httpx.Timeout(
        getattr(settings, "LLM_TIMEOUT_SECONDS", 20.0),
        connect=getattr(settings, "LLM_CONNECT_TIMEOUT_SECONDS", 5.0),
    ),
)

_DEFAULT_HEADERS = {
    "HTTP-Referer": "https://localhost:3000",
    "X-Title": "Support Docs Copilot",
}

def create_llm(
    model: str | None = None,
    temperature: float = 0,
    use_async_client: bool = True,
    api_key: str | None = None,
    base_url: str | None = None,
    max_retries: int = 1,
) -> ChatOpenAI:
    """Create a ChatOpenAI instance with standardized configuration."""
    _model = model or settings.LLM_MODEL
    kwargs = dict(
        model=_model,
        temperature=temperature,
        openai_api_key=api_key or settings.OPENROUTER_API_KEY,
        openai_api_base=base_url or settings.OPENROUTER_BASE_URL,
        default_headers=_DEFAULT_HEADERS,
        max_retries=max_retries,
    )
    if use_async_client:
        kwargs["http_async_client"] = _http_client
    logger.info(f"Creating LLM instance: model={_model}, temp={temperature}")
    return ChatOpenAI(**kwargs)

@lru_cache(maxsize=4)
def get_fast_llm() -> ChatOpenAI:
    """Fast model for primary generation."""
    return create_llm(model=settings.LLM_MODEL)

@lru_cache(maxsize=4)
def get_query_llm() -> ChatOpenAI:
    """Pooled lightweight model for query condensation, variants, and summarization."""
    return create_llm(
        model=getattr(settings, "FAST_LLM_MODEL", settings.LLM_MODEL),
        api_key=getattr(settings, "FAST_LLM_API_KEY", "") or settings.OPENROUTER_API_KEY,
        base_url=getattr(settings, "FAST_LLM_BASE_URL", "") or settings.OPENROUTER_BASE_URL,
    )

@lru_cache(maxsize=4)
def get_slow_llm() -> ChatOpenAI:
    """Slow reasoning model for retries."""
    return create_llm(model=getattr(settings, "SLOW_LLM_MODEL", settings.LLM_MODEL))
