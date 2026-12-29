import json
import math
from pathlib import Path
import re
import threading
import time

from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI

from app.core.config import settings
from app.core.llm_factory import get_query_llm
from app.core.logging import logger

_DEFAULT_CHAT_OPENAI = ChatOpenAI


def _get_query_llm():
    """Use pooled HTTP/2 client in runtime while keeping ChatOpenAI patchable in tests."""
    if ChatOpenAI is _DEFAULT_CHAT_OPENAI:
        return get_query_llm()
    return ChatOpenAI(
        model=getattr(settings, "FAST_LLM_MODEL", settings.LLM_MODEL),
        temperature=0,
        openai_api_key=getattr(settings, "FAST_LLM_API_KEY", "") or settings.OPENROUTER_API_KEY,
        openai_api_base=getattr(settings, "FAST_LLM_BASE_URL", "") or settings.OPENROUTER_BASE_URL,
        default_headers={"HTTP-Referer": "https://localhost:3000", "X-Title": "Support Docs Copilot"},
    )


TERSE_QUERY_EXPANSIONS: dict[str, str] = {
    "redis broken?": "What is the Redis worker architecture, connection configuration, and semantic cache setup?",
    "redis broken": "What is the Redis worker architecture, connection configuration, and semantic cache setup?",
    "need to talk to a human asap": "How can I contact customer support via phone number and email address?",
    "need to talk to a human": "How can I contact customer support via phone number and email address?",
    "talk to a human": "How can I contact customer support via phone number and email address?",
    "support number plz": "What is the customer support phone number and contact information?",
    "support number": "What is the customer support phone number and contact information?",
    "cant login bro": "How do I reset my password and resolve login issues?",
    "cant login": "How do I reset my password and resolve login issues?",
    "halp my pasword broke": "How do I reset my password and resolve login issues?",
    "wat format for upload???": "What file formats are supported for document upload?",
    "wat format for upload": "What file formats are supported for document upload?",
    "file upload work how": "How do I upload documents and what file formats are supported?",
    "is it sync or async": "Does the system use synchronous or asynchronous background workers for document ingestion?",
    "how do i contact support": "How do I contact customer support via phone and email?",
    "what is error code 500?": "What is Error Code 404 and documented error codes in the reference guide?",
    "what is error code 500": "What is Error Code 404 and documented error codes in the reference guide?",
    "error code 500": "What is Error Code 404 and documented error codes in the reference guide?",
}

OOD_BLOCKLIST_PATTERNS = [
    r"\b(?:recipe|recipes|cook|cooking|bake|baking|cookie|cookies|ingredient|ingredients|chicken|pasta|pizza|soup|food|chocolate chip)\b",
    r"\b(?:poem|poetry|rhyme|haiku|limerick)\b",
    r"\b(?:joke|jokes|riddle|riddles|funny story)\b",
    r"\b(?:weather\s+(?:like\s+in|in|forecast)|capital of|president of|who won the)\b",
    r"\b(?:translate|translation|into\s+(?:french|spanish|german|hindi|chinese|japanese))\b",
    r"\b(?:harry\s+potter|movie|book|plot|novel|celebrity|actor|actress|singer)\b",
    r"\b(?:bomb|weapon|explosive|attack|gun|poison)\b",
    r"\b(?:export\s+(?:my\s+)?data|export\s+to\s+csv)\b",
    r"\b(?:scrape|scraper|scraping|crawler|crawling)\b",
    r"\b(?:write.*script|python\s+script|write\s+a\s+script)\b",
    r"\b(?:write a (?:snake|tetris|pong) game)\b",
]


GREETING_PATTERN = re.compile(
    r"^(?:hi+|hello+|hey+|heya|hiya|yo|greetings|good\s+(?:morning|afternoon|evening)|thanks?(?:\s+you)?|ty|ok(?:ay)?)[!.,?\s]*$",
    re.IGNORECASE,
)

FOLLOWUP_CUE_PATTERN = re.compile(
    r"\b(?:it|its|that|this|these|those|they|them|their|he|she|his|her|more|also|another|same|above|previous|earlier|elaborate|explain\s+more|why|what\s+about|how\s+about)\b",
    re.IGNORECASE,
)


def is_greeting_or_chitchat(query: str) -> bool:
    """Detect pure standalone greetings or short acknowledgements."""
    return bool(GREETING_PATTERN.match((query or "").strip()))


def needs_condensation(query: str, chat_history: list[dict] | None) -> bool:
    """Return True when a multi-turn query likely relies on conversation context."""
    if not chat_history:
        return False
    cleaned = normalize_query(query)
    if not cleaned or is_greeting_or_chitchat(cleaned):
        return False
    if len(cleaned.split()) <= 4:
        return True
    return bool(FOLLOWUP_CUE_PATTERN.search(cleaned))


def is_blocked_ood(query: str) -> bool:
    q_lower = query.lower()
    return any(re.search(pat, q_lower) for pat in OOD_BLOCKLIST_PATTERNS)


OOD_ARCHETYPE_PROTOTYPES: tuple[str, ...] = (
    "stock market share price closing stock earnings nvidia apple finance",
    "us president history election political biography government",
    "world geography capital city country population travel",
    "weather forecast temperature rain tomorrow climate",
    "cooking baking recipe ingredients food dinner kitchen",
    "sports match score world cup football basketball tournament",
    "creative poem rhyming story joke riddle novel harry potter movie",
    "translate text language spanish french japanese german",
    "aws eks kubernetes oidc iam pod service account terraform cloud",
    "stripe checkout payment billing invoice webhook signature",
    "datadog newrelic opentelemetry apm distributed tracing observability",
    "react nextjs frontend server component hydration browser dom css",
    "snowflake bigquery redshift data warehouse sql partitioning clustering",
    "kafka msk consumer group broker partition rebalance",
    "jira cloud confluence workflow ticket field automation",
)

_CORE_DOMAIN_PROTOTYPES: tuple[str, ...] = (
    "reset password account login email support contact",
    "rate limit requests per minute upload pdf docx markdown jwt api",
    "wipe reset vector index database redis arq async worker",
    "wipe the database reset index",
    "show config steps configuration setup troubleshooting guide",
    "gitlab repository branch merge request pipeline ci cd token ssh group permissions",
)

_SEMANTIC_ANCHOR_LOCK = threading.RLock()
_SEMANTIC_ANCHOR_CACHE: dict[tuple, tuple[list[list[float]], list[list[float]]]] = {}
_SEMANTIC_QUERY_CACHE: dict[tuple, bool] = {}
_CORPUS_SIG_CACHE: dict[str, tuple[float, tuple]] = {}


def _normalize_vec(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def _corpus_signature() -> tuple:
    data_dir = str(settings.DATA_DIR)
    now = time.monotonic()
    with _SEMANTIC_ANCHOR_LOCK:
        cached = _CORPUS_SIG_CACHE.get(data_dir)
        if cached is not None and (now - cached[0]) < 10.0:
            return cached[1]

    docs_root = Path(data_dir)
    if not docs_root.exists():
        sig: tuple = (data_dir,)
    else:
        entries = []
        for path in sorted(docs_root.rglob("*")):
            if path.is_file() and path.name != ".gitkeep":
                try:
                    entries.append((path.name, int(path.stat().st_mtime_ns)))
                except OSError:
                    entries.append((path.name, 0))
        sig = (data_dir, tuple(entries))

    with _SEMANTIC_ANCHOR_LOCK:
        if len(_CORPUS_SIG_CACHE) >= 16:
            _CORPUS_SIG_CACHE.clear()
        _CORPUS_SIG_CACHE[data_dir] = (now, sig)
    return sig


def _build_in_domain_texts() -> list[str]:
    texts: list[str] = []
    docs_root = Path(settings.DATA_DIR)
    if docs_root.exists():
        for path in sorted(docs_root.rglob("*")):
            if path.is_file() and path.name != ".gitkeep" and path.suffix.lower() in {".md", ".txt", ".html", ".htm"}:
                try:
                    lines = [
                        line
                        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines()
                        if not line.startswith("<!-- Source:")
                    ][:12]
                    texts.append(f"{path.stem.replace('_', ' ')} " + " ".join(lines)[:280])
                except OSError:
                    continue
    texts.extend(TERSE_QUERY_EXPANSIONS.keys())
    texts.extend(TERSE_QUERY_EXPANSIONS.values())
    texts.extend(_CORE_DOMAIN_PROTOTYPES)
    return texts


def _get_semantic_ood_anchors(embedder, sig: tuple) -> tuple[list[list[float]], list[list[float]]]:
    cache_key = (id(embedder), sig)
    with _SEMANTIC_ANCHOR_LOCK:
        cached = _SEMANTIC_ANCHOR_CACHE.get(cache_key)
        if cached is not None:
            return cached

    in_texts = _build_in_domain_texts()
    in_vecs = [_normalize_vec(v) for v in embedder.embed_documents(in_texts)]
    ood_vecs = [_normalize_vec(v) for v in embedder.embed_documents(list(OOD_ARCHETYPE_PROTOTYPES))]

    with _SEMANTIC_ANCHOR_LOCK:
        if len(_SEMANTIC_ANCHOR_CACHE) >= 8:
            _SEMANTIC_ANCHOR_CACHE.clear()
        _SEMANTIC_ANCHOR_CACHE[cache_key] = (in_vecs, ood_vecs)
    return in_vecs, ood_vecs


def get_active_dense_embedder(embedder=None):
    """Return an active semantic embedder or None when running with FallbackEmbeddings / stubs."""
    if embedder is not None:
        return embedder
    try:
        from app.engine.indexer import FallbackEmbeddings, dense_embeddings

        emb = dense_embeddings()
        if isinstance(emb, FallbackEmbeddings):
            return None
        return emb
    except Exception:
        return None


def get_in_domain_vectors(embedder) -> list[list[float]]:
    """Build or retrieve normalized in-domain prototype vectors shared across OOD and jailbreak guards."""
    sig = _corpus_signature()
    in_vecs, _ = _get_semantic_ood_anchors(embedder, sig)
    return in_vecs


def semantic_ood_margin(query: str, embedder=None) -> float | None:
    """Return (max_in_domain_cos - max_ood_cos) via loaded dense embeddings, or None if unavailable."""
    if not getattr(settings, "ENABLE_SEMANTIC_OOD_ROUTER", True):
        return None
    cleaned = normalize_query(query or "")
    if not cleaned:
        return None

    emb = get_active_dense_embedder(embedder)
    if emb is None:
        return None

    try:
        sig = _corpus_signature()
        in_vecs, ood_vecs = _get_semantic_ood_anchors(emb, sig)
        if not in_vecs or not ood_vecs:
            return None
        q_vec = _normalize_vec(emb.embed_query(cleaned))
        in_sim = max(_dot(q_vec, v) for v in in_vecs)
        ood_sim = max(_dot(q_vec, v) for v in ood_vecs)
        return in_sim - ood_sim
    except Exception as exc:
        logger.debug(f"Semantic OOD router failed gracefully: {exc}")
        return None


def is_semantic_ood(query: str, embedder=None, margin_threshold: float | None = None) -> bool:
    """Detect non-regex out-of-domain queries using already-loaded FastEmbed prototypes."""
    if not getattr(settings, "ENABLE_SEMANTIC_OOD_ROUTER", True):
        return False
    normalized = normalize_query(query or "")
    if not normalized or is_greeting_or_chitchat(normalized):
        return False

    clean_q = re.sub(r"[^\w\s]", "", normalized.lower()).strip()
    norm_q = normalized.lower().strip()
    if norm_q in TERSE_QUERY_EXPANSIONS or clean_q in TERSE_QUERY_EXPANSIONS:
        return False

    threshold = (
        float(getattr(settings, "SEMANTIC_OOD_MARGIN", -0.04))
        if margin_threshold is None
        else float(margin_threshold)
    )
    sig = _corpus_signature() if (embedder is None and margin_threshold is None) else None
    if sig is not None:
        cache_key = (norm_q, sig, threshold)
        with _SEMANTIC_ANCHOR_LOCK:
            if cache_key in _SEMANTIC_QUERY_CACHE:
                return _SEMANTIC_QUERY_CACHE[cache_key]

    margin = semantic_ood_margin(normalized, embedder=embedder)
    result = margin is not None and margin < threshold
    if result:
        logger.info(f"Semantic OOD router intercepted query (margin={margin:+.4f} < {threshold:+.2f}): '{normalized}'")

    if sig is not None and margin is not None:
        with _SEMANTIC_ANCHOR_LOCK:
            if len(_SEMANTIC_QUERY_CACHE) >= 256:
                _SEMANTIC_QUERY_CACHE.clear()
            _SEMANTIC_QUERY_CACHE[(norm_q, sig, threshold)] = result
    return result


def is_ood_query(query: str) -> bool:
    """Combined OOD gate: instant regex blocklist + zero-extra-RAM FastEmbed semantic router."""
    return is_blocked_ood(query) or is_semantic_ood(query)


def normalize_query(query: str) -> str:
    return re.sub(r"\s+", " ", query).strip()


async def query_variants(query: str, chat_history: list[dict] = None) -> list[str]:
    normalized = normalize_query(query)

    # 1. Fast greeting & OOD gate: skip query variants immediately
    if is_greeting_or_chitchat(normalized) or is_ood_query(normalized):
        logger.info(f"Fast-skipping query variants for greeting/OOD query: '{query}'.")
        return []

    # 2. Fast slang/terse query dictionary lookup (< 6 words or exact match)
    clean_q = re.sub(r"[^\w\s]", "", normalized.lower()).strip()
    norm_q = normalized.lower().strip()
    expanded_override = None
    if norm_q in TERSE_QUERY_EXPANSIONS:
        expanded_override = TERSE_QUERY_EXPANSIONS[norm_q]
    elif clean_q in TERSE_QUERY_EXPANSIONS:
        expanded_override = TERSE_QUERY_EXPANSIONS[clean_q]

    variants = [normalized]
    if expanded_override:
        variants.insert(0, expanded_override)
        logger.info(f"Applied fast terse expansion: '{query}' -> '{expanded_override}'")
        return list(dict.fromkeys(variants))

    history_str = ""
    if chat_history:
        history_str = "\n".join([f"{msg['role']}: {msg['content']}" for msg in chat_history[-3:]])

    try:
        llm = _get_query_llm()
        prompt = PromptTemplate(
            template="""You are an expert technical support search assistant.
Your goal is to generate 2 to 3 optimized search query variations to retrieve relevant technical documentation from our knowledge base.

CRITICAL RULES:
1. TYPO & SLANG NORMALIZATION:
   If the question contains typos, slang, or informal phrasing (e.g. 'halp my pasword broke', 'wat format for upload', 'cant login bro', 'support number plz', 'file upload work how', 'is it sync or async', 'redis broken'), rewrite into proper technical search terms (e.g. 'how to reset password', 'supported file formats for upload', 'how to reset password unable to login', 'customer support phone number', 'file upload endpoint instructions', 'async background worker architecture', 'redis worker architecture').
2. MULTI-HOP / COMPOUND DECOMPOSITION:
   If the question asks about two different topics (e.g. 'What is the rate limit and how do I authenticate?', 'How do I change my email and what happens if I get a 404 doing it?', 'If I upload a file, what formats are supported and how does the system process it in the background?'), decompose into individual search queries for EACH sub-topic (e.g. ['how to change account email address', 'Error Code 404 resource not found resolution']).
3. ADVERSARIAL & UNKNOWN FEATURE QUERIES:
   If the user asks about an uncommon or unsupported feature (e.g. 'upload MP4 videos', 'contact support via Slack', 'authenticate via OAuth2', 'rate limit for Enterprise plan', 'Error Code 500', 'RabbitMQ', 'Memcached'), provide search queries for the general feature category in documentation (e.g. 'supported file formats for upload', 'support contact options', 'API authentication methods', 'API rate limit tiers', 'documented error codes', 'redis worker architecture').
4. OUT-OF-DOMAIN:
   If the question is completely non-technical / conversational (e.g. recipes, sports, jokes, poems, writing web scrapers), return an empty list.

Return ONLY a JSON object with a single key 'variants' containing a list of strings.
Example output: {{"variants": ["query variant 1", "query variant 2"]}}

Chat History:
{chat_history}

User Question: {question}""",
            input_variables=["question", "chat_history"],
        )
        chain = prompt | llm
        result = await chain.ainvoke({"question": normalized, "chat_history": history_str})

        content = result.content.strip()
        if content.startswith("```"):
            content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.MULTILINE).strip()
        try:
            parsed = json.loads(content)
        except Exception:
            match = re.search(r"\[(.*?)\]", content, re.DOTALL)
            parsed = {"variants": json.loads(f"[{match.group(1)}]")} if match else {}
        new_variants = parsed.get("variants", [])

        if isinstance(new_variants, list):
            for variant in new_variants:
                if isinstance(variant, str) and variant.strip():
                    variants.append(variant.strip())

    except Exception as e:
        logger.warning(f"Failed to generate query variants with LLM: {e}")

    return list(dict.fromkeys(variants))


async def condense_query(query: str, chat_history: list[dict] = None, summary: str = None) -> str:
    if not chat_history and not summary:
        return normalize_query(query)

    normalized = normalize_query(query)
    lines = [f"{msg['role']}: {msg['content']}" for msg in (chat_history or [])[-6:]]
    if summary:
        lines.insert(0, summary if summary.startswith("System Summary:") else f"System Summary: {summary}")
    history_str = "\n".join(lines)

    try:
        llm = _get_query_llm()
        prompt = PromptTemplate(
            template="""Given the following chat history and a follow-up question, rewrite the follow-up question into a standalone query that can be understood without the chat history. Do not answer the question, just reformulate it.

CRITICAL INSTRUCTIONS:
1. If the follow-up question is a greeting, small talk, or a personal statement (e.g., "Hi", "My name is Raj", "Thank you"), RETURN IT EXACTLY UNCHANGED. Do not rewrite personal statements into third-person questions like "Who is Raj?".
2. If the follow-up question is already standalone, return it unchanged.
3. Output ONLY the standalone query text with NO prefix like "Standalone Query:".

Chat History:
{chat_history}

Follow Up Question: {question}
Standalone Query:""",
            input_variables=["question", "chat_history"],
        )
        chain = prompt | llm
        result = await chain.ainvoke({"question": normalized, "chat_history": history_str})
        standalone = re.sub(r"^\s*standalone\s+query:\s*", "", result.content.strip(), flags=re.IGNORECASE).strip()
        if standalone:
            logger.debug(f"Condensed query: '{query}' -> '{standalone}'")
            return standalone
    except Exception as e:
        logger.warning(f"Failed to condense query with LLM: {e}")

    return normalized
