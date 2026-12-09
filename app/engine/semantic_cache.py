import asyncio
import hashlib
import json
import logging
import math
import re
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import settings
from app.core.queue import get_redis_client
from app.engine.indexer import dense_embeddings

logger = logging.getLogger(__name__)

_cache_verifier = None


def _cache_key(query: str) -> str:
    normalized = (query or "").strip().lower()
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:24]
    return f"semantic_cache:{digest}"


def get_cache_verifier(model_name: Optional[str] = None):
    """Singleton getter for optional Tier B Cross-Encoder verifier (disabled in lightweight mode)."""
    global _cache_verifier
    if _cache_verifier is None:
        if not getattr(settings, "CACHE_CROSS_ENCODER_ENABLED", True):
            return None
        if getattr(settings, "CACHE_VERIFIER_MODE", "lightweight").lower() != "cross_encoder":
            return None
        model = model_name or getattr(settings, "CACHE_CROSS_ENCODER_MODEL", "BAAI/bge-reranker-base")
        try:
            from sentence_transformers import CrossEncoder
            logger.info(f"Initializing Tier B Cross-Encoder cache verifier: {model}")
            _cache_verifier = CrossEncoder(model)
        except Exception as e:
            logger.warning(f"Failed to load Tier B Cross-Encoder verifier ({e})")
            return None
    return _cache_verifier


_CACHE_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "could", "do", "does",
    "for", "from", "get", "how", "i", "in", "into", "is", "it", "its", "me", "my",
    "of", "on", "or", "our", "please", "plz", "should", "tell", "that", "the",
    "there", "these", "they", "this", "to", "us", "was", "we", "what", "when",
    "where", "which", "who", "why", "will", "with", "would", "you", "your",
})

_CANONICAL_TOKENS = {
    "change": "reset",
    "update": "reset",
    "recover": "reset",
    "forgot": "reset",
    "reset": "reset",
    "reach": "contact",
    "talk": "contact",
    "call": "contact",
    "contact": "contact",
    "signin": "auth",
    "login": "auth",
    "authenticate": "auth",
    "authentication": "auth",
    "authorization": "auth",
    "auth": "auth",
    "wipe": "delete",
    "clear": "delete",
    "remove": "delete",
    "delete": "delete",
    "allowed": "supported",
    "accepted": "supported",
    "accept": "supported",
    "support": "support",
    "supported": "supported",
    "uploads": "upload",
    "uploading": "upload",
    "upload": "upload",
    "formats": "format",
    "format": "format",
    "videos": "video",
    "video": "video",
    "files": "file",
    "file": "file",
    "emails": "email",
    "email": "email",
    "passwords": "password",
    "password": "password",
    "errors": "error",
    "error": "error",
    "limits": "limit",
    "limit": "limit",
    "workers": "worker",
    "worker": "worker",
}

_DISCRIMINANT_TOKENS = frozenset({
    "mp4", "avi", "mov", "mkv", "video", "xml", "json", "csv", "yaml", "pdf",
    "docx", "txt", "html", "markdown", "oauth", "oauth2", "jwt", "saml", "sso",
    "rabbitmq", "kafka", "memcached", "redis", "slack", "discord", "teams",
    "enterprise", "pro", "free", "username", "email", "password", "export",
    "import", "delete", "reset", "upload", "download", "async", "sync",
})


def _extract_discriminants(text: str) -> set[str]:
    """Extract numbers, uppercase acronyms/formats, paths, and specific feature tokens."""
    discs: set[str] = set()
    for num in re.findall(r"\b\d+(?:\.\d+)*\b", text):
        discs.add(f"num:{num}")
    for path in re.findall(r"/[a-z0-9_/-]+", text.lower()):
        discs.add(f"path:{path}")
    for raw_tok in re.findall(r"\b[A-Za-z0-9_-]{2,}\b", text):
        low = _CANONICAL_TOKENS.get(raw_tok.lower(), raw_tok.lower())
        if (any(c.isupper() for c in raw_tok) and any(c.isdigit() for c in raw_tok)) or (
            raw_tok.isupper() and len(raw_tok) >= 2 and low not in _CACHE_STOPWORDS
        ):
            discs.add(low)
        elif low in _DISCRIMINANT_TOKENS:
            discs.add(low)
    return discs


def _canonical_content_tokens(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
    out: set[str] = set()
    for tok in tokens:
        if tok in _CACHE_STOPWORDS:
            continue
        out.add(_CANONICAL_TOKENS.get(tok, tok))
    return out


def _lightweight_bleed_score(query: str, cached_query: str) -> float:
    """
    Zero-PyTorch Tier B semantic bleed verifier (<1 ms, ~0 MB RAM).
    Rejects numeric/code mismatches (404 vs 500) and asymmetric feature tokens
    (MP4 vs general formats, OAuth2 vs JWT, Enterprise vs default), while
    accepting genuine paraphrases (change password <-> reset password).
    """
    nums_q = set(re.findall(r"\b\d+(?:\.\d+)*\b", query))
    nums_c = set(re.findall(r"\b\d+(?:\.\d+)*\b", cached_query))
    if nums_q != nums_c:
        return 0.10

    disc_q = _extract_discriminants(query)
    disc_c = _extract_discriminants(cached_query)
    if disc_q != disc_c:
        return 0.25

    toks_q = _canonical_content_tokens(query)
    toks_c = _canonical_content_tokens(cached_query)
    if not toks_q or not toks_c:
        return 0.0

    overlap = (2.0 * len(toks_q & toks_c)) / (len(toks_q) + len(toks_c))
    return round(overlap, 4)


def verify_cache_match_sync(query: str, cached_query: str, threshold: float = 0.75) -> Tuple[bool, float]:
    """
    Tier B: Semantic bleed verification.
    Uses lightweight zero-PyTorch entity/overlap check by default (safe for 1 GB RAM
    instances like t2.micro), or optional Cross-Encoder when CACHE_VERIFIER_MODE='cross_encoder'.
    """
    q1 = re.sub(r"[^\w\s]", "", query).strip().lower()
    q2 = re.sub(r"[^\w\s]", "", cached_query).strip().lower()
    if q1 == q2:
        return True, 1.0

    verifier = get_cache_verifier()
    if verifier is None:
        score = _lightweight_bleed_score(query, cached_query)
        return score >= threshold, score

    try:
        scores = verifier.predict([(query, cached_query), (cached_query, query)])
        fwd_score = float(scores[0])
        bwd_score = float(scores[1])
        min_score = min(fwd_score, bwd_score)
        is_match = min_score >= threshold
        return is_match, min_score
    except Exception as e:
        logger.warning(f"Tier B Cross-Encoder prediction failed ({e}), falling back to lightweight bleed check")
        score = _lightweight_bleed_score(query, cached_query)
        return score >= threshold, score


async def verify_cache_match(query: str, cached_query: str, threshold: float = 0.75) -> Tuple[bool, float]:
    """Verify semantic cache match (offloads to thread only when neural Cross-Encoder is enabled)."""
    if getattr(settings, "CACHE_VERIFIER_MODE", "lightweight").lower() != "cross_encoder":
        return verify_cache_match_sync(query, cached_query, threshold)
    return await asyncio.to_thread(verify_cache_match_sync, query, cached_query, threshold)


def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    if not vec1 or not vec2 or len(vec1) != len(vec2):
        return 0.0
    dot_product = sum(a * b for a, b in zip(vec1, vec2))
    norm_a = math.sqrt(sum(a * a for a in vec1))
    norm_b = math.sqrt(sum(b * b for b in vec2))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot_product / (norm_a * norm_b)


async def _scan_cache_keys(redis, pattern="semantic_cache:*", count=100):
    """Use SCAN cursor instead of KEYS to avoid blocking Redis."""
    keys = []
    cursor = 0
    while True:
        cursor, batch = await redis.scan(cursor=cursor, match=pattern, count=50)
        keys.extend(batch)
        if cursor == 0 or len(keys) >= count:
            break
    return keys[:count]


async def get_cached_answer(query: str, similarity_threshold: Optional[float] = None) -> Optional[Dict[str, Any]]:
    """
    Dual-Tier Semantic Cache Retrieval:
    1. Vector Similarity: Scans Redis candidates with cosine similarity >= similarity_threshold.
    2. Tier B (Cross-Encoder Verifier): Evaluates cross-attention between incoming query and
       cached query to reject semantic bleed (directional contradictions, format mismatches, etc.).
    """
    try:
        redis = await get_redis_client()
        keys = await _scan_cache_keys(redis)
        if not keys:
            return None

        sim_threshold = similarity_threshold if similarity_threshold is not None else getattr(settings, "CACHE_SIMILARITY_THRESHOLD", 0.88)
        ce_threshold = getattr(settings, "CACHE_CROSS_ENCODER_THRESHOLD", 0.75)
        ce_enabled = getattr(settings, "CACHE_CROSS_ENCODER_ENABLED", True)

        embedder = dense_embeddings()
        query_vec = await asyncio.to_thread(embedder.embed_query, query)

        # 1. Gather vector candidates
        candidates = []
        keys_to_check = keys[:100]
        if keys_to_check:
            raw_values = await redis.mget(*keys_to_check)
            for raw in raw_values:
                if not raw:
                    continue
                data = json.loads(raw)
                cached_vec = data.get("embedding")
                if not cached_vec:
                    continue

                sim = cosine_similarity(query_vec, cached_vec)
                if sim >= sim_threshold:
                    candidates.append((sim, data))

        if not candidates:
            logger.info(f"Semantic cache MISS (no candidates above vector threshold {sim_threshold}) for query: '{query}'")
            return None

        # Sort candidates by vector similarity descending
        candidates.sort(key=lambda x: x[0], reverse=True)

        # 2. Tier B: Cross-Encoder Semantic Precision Verification
        for sim, data in candidates:
            cached_query = data.get("query", "")
            if not cached_query:
                continue

            if ce_enabled:
                is_valid, ce_score = await verify_cache_match(query, cached_query, threshold=ce_threshold)
                if not is_valid:
                    logger.info(
                        f"Semantic cache Tier B Cross-Encoder REJECTED bleed match: '{query}' <-> '{cached_query}' "
                        f"(sim: {sim:.4f}, CE score: {ce_score:.4f} < {ce_threshold})"
                    )
                    continue

                logger.info(
                    f"Semantic cache Tier B HIT: '{query}' <-> '{cached_query}' "
                    f"(sim: {sim:.4f}, CE score: {ce_score:.4f} >= {ce_threshold})"
                )
            else:
                ce_score = sim
                logger.info(f"Semantic cache HIT (vector only): '{query}' (sim: {sim:.4f} >= {sim_threshold})")

            # Verified cache hit found
            formatted_sources = []
            for s in data.get("sources", []):
                src_dict = dict(s) if isinstance(s, dict) else {"source": str(s)}
                if "snippet" not in src_dict:
                    src_dict["snippet"] = src_dict.get("page_content", src_dict.get("source", data["answer"]))[:250]
                if "source" not in src_dict:
                    src_dict["source"] = src_dict.get("doc_id", "cached_doc")
                formatted_sources.append(src_dict)

            return {
                "answer": data["answer"],
                "sources": formatted_sources,
                "confidence": data.get("confidence", 0.99),
                "cached": True,
                "similarity": sim,
                "cross_encoder_score": ce_score
            }

        logger.info(f"Semantic cache MISS (all {len(candidates)} vector candidates rejected by Tier B Cross-Encoder) for query: '{query}'")
        return None

    except Exception as e:
        logger.warning(f"Semantic cache lookup failed ({e})")
        return None


def _format_cached_sources(sources: List[Any]) -> List[Dict[str, Any]]:
    formatted_sources: List[Dict[str, Any]] = []
    for s in sources:
        if isinstance(s, dict):
            src_dict = dict(s)
            if "snippet" not in src_dict:
                src_dict["snippet"] = src_dict.get("page_content", src_dict.get("source", str(s)))[:250]
            if "source" not in src_dict:
                src_dict["source"] = src_dict.get("doc_id", "cached_doc")
            formatted_sources.append(src_dict)
        elif hasattr(s, "dict") or hasattr(s, "model_dump"):
            src_dict = s.model_dump() if hasattr(s, "model_dump") else s.dict()
            if "snippet" not in src_dict:
                src_dict["snippet"] = getattr(s, "page_content", str(s))[:250]
            if "source" not in src_dict:
                src_dict["source"] = getattr(s, "metadata", {}).get("source", getattr(s, "metadata", {}).get("doc_id", "cached_doc"))
            formatted_sources.append(src_dict)
        elif hasattr(s, "page_content"):
            formatted_sources.append({
                "source": getattr(s, "metadata", {}).get("source", getattr(s, "metadata", {}).get("doc_id", "cached_doc")),
                "doc_id": getattr(s, "metadata", {}).get("doc_id", "cached_doc"),
                "snippet": s.page_content[:250],
            })
        else:
            formatted_sources.append({"source": "cached_doc", "snippet": str(s)[:250]})
    return formatted_sources


async def set_cached_answer(query: str, answer: str, sources: List[Any], confidence: float, ttl_seconds: int = 86400) -> None:
    try:
        redis = await get_redis_client()
        embedder = dense_embeddings()
        query_vec = await asyncio.to_thread(embedder.embed_query, query)
        formatted_sources = _format_cached_sources(sources)

        key = _cache_key(query)
        payload = {
            "query": query,
            "embedding": query_vec,
            "answer": answer,
            "sources": formatted_sources,
            "confidence": confidence
        }
        await redis.setex(key, ttl_seconds, json.dumps(payload))
        logger.info(f"Cached semantic answer for query: '{query}'")

        # LRU eviction: keep cache size bounded
        all_keys = await _scan_cache_keys(redis, count=600)
        if len(all_keys) > 500:
            ttls = []
            for k in all_keys:
                ttl = await redis.ttl(k)
                ttls.append((k, ttl))
            ttls.sort(key=lambda x: x[1])
            to_remove = ttls[:len(all_keys) - 500]
            if to_remove:
                await redis.delete(*[k for k, _ in to_remove])
                logger.info(f"LRU eviction: removed {len(to_remove)} oldest cache entries")
    except Exception as e:
        logger.warning(f"Failed to set semantic cache ({e})")


async def batch_set_cached_answers(entries: List[Dict[str, Any]], ttl_seconds: int = 86400) -> int:
    """Pre-warm semantic cache entries in a single batched embedding pass + Redis pipeline."""
    if not entries:
        return 0
    try:
        redis = await get_redis_client()
        keys = [_cache_key(e["query"]) for e in entries]
        existing = await redis.mget(*keys)
        pending = [
            (key, entry)
            for key, entry, val in zip(keys, entries, existing)
            if not val
        ]
        if not pending:
            return 0

        embedder = dense_embeddings()
        queries = [entry["query"] for _, entry in pending]
        vectors = await asyncio.to_thread(embedder.embed_documents, queries)

        pipe = redis.pipeline()
        for (key, entry), vec in zip(pending, vectors):
            payload = {
                "query": entry["query"],
                "embedding": vec,
                "answer": entry["answer"],
                "sources": _format_cached_sources(entry.get("sources", [])),
                "confidence": entry.get("confidence", 0.99),
            }
            pipe.setex(key, ttl_seconds, json.dumps(payload))
        await pipe.execute()
        return len(pending)
    except Exception as e:
        logger.warning(f"Batch semantic cache seeding failed ({e})")
        return 0
