import asyncio
import logging
import re
from typing import List, Tuple

from langchain_core.documents import Document
from qdrant_client import models

from app.core.config import settings
from app.core.dependencies import get_qdrant_client
from app.engine.document_registry import load_registry
from app.engine.indexer import open_vector_store
from app.engine.query_transform import is_blocked_ood, is_greeting_or_chitchat, query_variants

try:
    from langsmith import traceable
except ImportError:  # pragma: no cover
    def traceable(*args, **kwargs):
        def decorator(fn):
            return fn
        return decorator

logger = logging.getLogger(__name__)

COMPOUND_SPLIT_PATTERN = re.compile(
    r"\s+(?:and\s+what\s+happens\s+if|and\s+what\s+if|and\s+how\s+do\s+i|and\s+how\s+to|as\s+well\s+as|and\s+also)\s+",
    re.IGNORECASE,
)


def decompose_query(question: str) -> list[str]:
    """Decompose compound questions with multiple intents."""
    parts = COMPOUND_SPLIT_PATTERN.split(question)
    cleaned = [p.strip(" ?.,") for p in parts if len(p.strip(" ?.,")) > 3]
    if len(cleaned) > 1:
        return [c if c.endswith("?") else f"{c}?" for c in cleaned]
    return [question]


def get_retriever():
    qdrant = open_vector_store()
    return qdrant.as_retriever(search_kwargs={"k": settings.RETRIEVAL_TOP_K})


def reciprocal_rank_fusion(
    ranked_result_lists: List[List[Tuple[Document, float]]],
    k: int = 60,
) -> List[Document]:
    """
    Combines multiple ranked document lists into a unified list using Reciprocal Rank Fusion (RRF).
    """
    rrf_scores = {}
    doc_store = {}

    for ranked_list in ranked_result_lists:
        for rank, (doc, score) in enumerate(ranked_list, start=1):
            key = doc.metadata.get("chunk_id") or doc.page_content[:120]
            if key not in doc_store:
                doc_store[key] = doc
                doc.metadata["similarity_score"] = float(score)
            else:
                # Keep highest vector similarity score across queries
                doc_store[key].metadata["similarity_score"] = max(
                    doc_store[key].metadata.get("similarity_score", 0.0),
                    float(score),
                )
            rrf_scores[key] = rrf_scores.get(key, 0.0) + (1.0 / (k + rank))

    # Sort documents by RRF score
    sorted_keys = sorted(rrf_scores.keys(), key=lambda k_id: rrf_scores[k_id], reverse=True)
    fused_docs = []
    for k_id in sorted_keys:
        doc = doc_store[k_id]
        doc.metadata["rrf_score"] = rrf_scores[k_id]
        fused_docs.append(doc)
    return fused_docs


@traceable(name="qdrant_vector_search", run_type="retriever")
async def _search_single_query(qdrant, query_text: str, k: int) -> List[Tuple[Document, float]]:
    """Run vector similarity search for a single query string."""
    try:
        if hasattr(qdrant, "asimilarity_search_with_score"):
            return await qdrant.asimilarity_search_with_score(query_text, k=k)
        docs = await qdrant.as_retriever(search_kwargs={"k": k}).ainvoke(query_text)
        return [(doc, 0.85) for doc in docs]
    except Exception as exc:
        logger.warning(f"Qdrant similarity search failed for '{query_text[:60]}': {exc}")
        return []


def _fetch_mentioned_source_docs_sync(question: str) -> List[Tuple[Document, float]]:
    """Fetch chunks directly when the user names an indexed file (e.g. rest_endpoints_guide.md)."""
    q_lower = (question or "").lower()
    if not q_lower:
        return []
    try:
        registry = load_registry()
    except Exception:
        return []

    mentioned_sources: list[str] = []
    for record in registry.values():
        source = (record.get("source") or "").strip()
        if not source:
            continue
        stem = source.rsplit(".", 1)[0].lower()
        if source.lower() in q_lower or (len(stem) >= 5 and stem in q_lower):
            mentioned_sources.append(source)

    if not mentioned_sources:
        return []

    client = get_qdrant_client()
    results: List[Tuple[Document, float]] = []
    for source in mentioned_sources[:2]:
        try:
            points, _ = client.scroll(
                collection_name=settings.COLLECTION_NAME,
                scroll_filter=models.Filter(
                    must=[models.FieldCondition(key="metadata.source", match=models.MatchValue(value=source))]
                ),
                limit=10,
                with_payload=True,
                with_vectors=False,
            )
            for point in points:
                payload = point.payload or {}
                content = payload.get("page_content", "")
                metadata = dict(payload.get("metadata") or {})
                if content:
                    results.append((Document(page_content=content, metadata=metadata), 0.92))
        except Exception as exc:
            logger.debug(f"Metadata source scroll failed for '{source}': {exc}")
    return results


async def retrieve_documents(question: str, chat_history: list[dict] = None, return_variants: bool = False):
    # 1. Fast greeting & OOD blocklist: skip local retrieval immediately
    if is_greeting_or_chitchat(question) or is_blocked_ood(question):
        logger.info(f"Greeting/OOD fast-skip matched for query: '{question}'. Skipping local retrieval.")
        if return_variants:
            return [], [question]
        return []

    qdrant = open_vector_store()

    # Check if query is compound / multi-part
    sub_queries = decompose_query(question)
    is_compound = len(sub_queries) > 1 or any(sep in question.lower() for sep in [" and ", " as well as ", " also ", "? "]) or question.count("?") > 1

    # Run primary search (and explicit filename lookup if a doc name is mentioned)
    primary_task = _search_single_query(qdrant, question, settings.RETRIEVAL_TOP_K)
    source_task = asyncio.to_thread(_fetch_mentioned_source_docs_sync, question)
    primary_results, mentioned_results = await asyncio.gather(primary_task, source_task)

    if mentioned_results:
        logger.info(f"Fetched {len(mentioned_results)} chunks via explicit source filename match.")
        seen_keys: set[str] = set()
        merged_docs: List[Document] = []
        for doc, sim in mentioned_results:
            key = doc.metadata.get("chunk_id") or doc.page_content[:120]
            if key not in seen_keys:
                seen_keys.add(key)
                doc.metadata["similarity_score"] = float(sim)
                merged_docs.append(doc)
        for doc, sim in primary_results:
            key = doc.metadata.get("chunk_id") or doc.page_content[:120]
            if key not in seen_keys:
                seen_keys.add(key)
                doc.metadata["similarity_score"] = float(sim)
                merged_docs.append(doc)
        final_docs = merged_docs[:10]
        if return_variants:
            return final_docs, [question]
        return final_docs

    top_sim = max([score for _, score in primary_results] + [0.0])

    # For simple single-topic queries with strong match (>= 0.78), skip expensive LLM query expansion
    if top_sim >= 0.78 and not is_compound and primary_results:
        logger.info(f"Direct retrieval hit strong similarity ({top_sim:.4f} >= 0.78). Skipping query expansion.")
        direct_docs = []
        for doc, score in primary_results:
            doc.metadata["similarity_score"] = float(score)
            direct_docs.append(doc)
        final_docs = direct_docs[:4]
        if return_variants:
            return final_docs, [question]
        return final_docs

    # Gather query variants
    variants = await query_variants(question, chat_history)

    # Merge sub-queries from decomposition into variants
    all_queries = [question]
    for sq in sub_queries:
        if sq not in all_queries:
            all_queries.append(sq)
    for v in variants:
        if v not in all_queries:
            all_queries.append(v)

    # Collect ranked lists concurrently for all query variants
    all_ranked_lists = [primary_results]
    if len(all_queries) > 1:
        extra_lists = await asyncio.gather(
            *[_search_single_query(qdrant, q, settings.RETRIEVAL_TOP_K) for q in all_queries[1:]]
        )
        all_ranked_lists.extend(extra_lists)

    fused_docs = reciprocal_rank_fusion(all_ranked_lists)

    logger.info(
        "retrieval completed query_count=%s returned_chunks=%s is_compound=%s",
        len(all_queries),
        len(fused_docs),
        is_compound,
    )

    # If compound query, pass up to 10 candidates to reranker; if single-topic, pass 6
    max_candidates = 10 if is_compound else 6
    final_docs = fused_docs[:max_candidates]
    if return_variants:
        return final_docs, all_queries
    return final_docs


def get_reranked_retriever():
    return get_retriever()
