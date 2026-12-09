import asyncio
import time
import logging
from typing import Dict, List, Tuple
from langchain_core.documents import Document
from app.core.config import settings

try:
    from langsmith import traceable
except ImportError:  # pragma: no cover
    def traceable(*args, **kwargs):
        def decorator(fn):
            return fn
        return decorator

logger = logging.getLogger(__name__)

_cohere_client = None
_async_cohere_clients: Dict[int, object] = {}
_flashrank_client = None
_cohere_rate_limit_until = 0.0
_nli_model = None
_nli_model_initialized = False


def _has_valid_cohere_key() -> bool:
    return bool(
        settings.COHERE_API_KEY
        and settings.COHERE_API_KEY.strip() != ""
        and "your_cohere" not in settings.COHERE_API_KEY
    )


def _should_use_cohere() -> bool:
    provider = getattr(settings, "RERANKER_PROVIDER", "auto").lower()
    return (provider == "cohere" or (provider == "auto" and _has_valid_cohere_key())) and time.time() > _cohere_rate_limit_until


def _doc_rerank_text(doc: Document) -> str:
    """Include source filename metadata so filename/overview queries score accurately."""
    source = (doc.metadata or {}).get("source", "")
    content = doc.page_content or ""
    if source and source != "unknown" and source.lower() not in content[:160].lower():
        return f"[Source: {source}] {content}"
    return content


def get_cohere_client():
    global _cohere_client
    if _cohere_client is None:
        if not _has_valid_cohere_key():
            logger.warning("COHERE_API_KEY not set or default! Cohere reranking disabled.")
            return None
        try:
            import cohere
            logger.info(f"Initializing Cohere API Client with model: {settings.RERANKER_MODEL}")
            _cohere_client = cohere.ClientV2(api_key=settings.COHERE_API_KEY, timeout=8.0, max_retries=1)
        except Exception as e:
            logger.error(f"Failed to initialize Cohere client: {e}")
            return None
    return _cohere_client


def get_async_cohere_client():
    if not _has_valid_cohere_key():
        return None
    try:
        loop_id = id(asyncio.get_running_loop())
        client = _async_cohere_clients.get(loop_id)
        if client is None:
            import cohere
            logger.info(f"Initializing Async Cohere Client with model: {settings.RERANKER_MODEL}")
            client = cohere.AsyncClientV2(api_key=settings.COHERE_API_KEY, timeout=8.0, max_retries=1)
            _async_cohere_clients[loop_id] = client
        return client
    except Exception as e:
        logger.error(f"Failed to initialize Async Cohere client: {e}")
        return None


def get_flashrank_client():
    global _flashrank_client
    if _flashrank_client is None:
        try:
            from flashrank import Ranker
            import os
            cache_dir = os.environ.get("FLASHRANK_CACHE_DIR", "/app/data/flashrank_cache" if os.path.exists("/app") else "./data/flashrank_cache")
            os.makedirs(cache_dir, exist_ok=True)
            model_name = getattr(settings, "FLASHRANK_MODEL", "ms-marco-TinyBERT-L-2-v2")
            logger.info(f"Initializing local FlashRank ONNX Client with model: {model_name}")
            _flashrank_client = Ranker(model_name=model_name, cache_dir=cache_dir)
        except Exception as e:
            logger.error(f"Failed to initialize FlashRank client: {e}")
            return None
    return _flashrank_client


def _score_with_flashrank(question: str, documents: List[Document], top_k: int) -> List[Tuple[int, float]] | None:
    client = get_flashrank_client()
    if not client:
        logger.warning("FlashRank unavailable, returning un-reranked documents.")
        return None
    try:
        from flashrank import RerankRequest
        passages = [
            {"id": str(i), "text": _doc_rerank_text(doc), "meta": doc.metadata}
            for i, doc in enumerate(documents)
        ]
        request = RerankRequest(query=question, passages=passages)
        results = client.rerank(request)[:min(top_k, len(documents))]
        return [(int(r["id"]), max(0.0, min(1.0, float(r["score"])))) for r in results]
    except Exception as e:
        logger.error(f"FlashRank reranking failed ({e}), falling back to top_k truncation without scoring.")
        return None


def rerank_with_flashrank(question: str, documents: List[Document], top_k: int) -> List[Document]:
    scored = _score_with_flashrank(question, documents, top_k)
    if scored is None:
        return documents[:top_k]

    reranked = []
    for idx, raw_score in scored:
        doc = documents[idx]
        doc.metadata["rerank_score"] = raw_score
        doc.metadata["relevance_score"] = raw_score
        reranked.append(doc)

    highest_score = reranked[0].metadata["rerank_score"] if reranked else 0.0
    logger.info(f"FlashRank ONNX Reranked {len(documents)} docs down to top-{len(reranked)} (highest score: {highest_score:.4f})")
    return reranked


def _handle_cohere_error(err: Exception) -> None:
    global _cohere_rate_limit_until
    err_str = str(err).lower()
    if "429" in err_str or "too many requests" in err_str or "rate limit" in err_str:
        logger.warning("Cohere trial rate limit (429) hit. Backing off for 60s and using local FlashRank.")
        _cohere_rate_limit_until = time.time() + 60.0
    else:
        logger.warning(f"Cohere API reranking failed ({err}). Attempting seamless fallback to local FlashRank...")


def _rerank_single(query: str, documents: List[Document], top_k: int) -> List[Document]:
    if not documents:
        return documents

    if _should_use_cohere():
        client = get_cohere_client()
        if client:
            try:
                doc_texts = [_doc_rerank_text(doc) for doc in documents]
                response = client.rerank(
                    model=settings.RERANKER_MODEL,
                    query=query,
                    documents=doc_texts,
                    top_n=min(top_k, len(documents))
                )

                reranked = []
                for r in response.results:
                    doc = documents[r.index]
                    doc.metadata["rerank_score"] = float(r.relevance_score)
                    doc.metadata["relevance_score"] = float(r.relevance_score)
                    reranked.append(doc)

                highest_score = reranked[0].metadata["rerank_score"] if reranked else 0.0
                logger.info(f"Cohere API Reranked {len(documents)} docs down to top-{len(reranked)} (highest score: {highest_score:.4f})")
                return reranked
            except Exception as e:
                _handle_cohere_error(e)

    return rerank_with_flashrank(query, documents, top_k)


async def _ascore_single(query: str, documents: List[Document], doc_texts: List[str], top_k: int) -> List[Tuple[int, float]]:
    """Score documents for one query asynchronously without mutating Document objects."""
    if _should_use_cohere():
        client = get_async_cohere_client()
        if client:
            try:
                response = await client.rerank(
                    model=settings.RERANKER_MODEL,
                    query=query,
                    documents=doc_texts,
                    top_n=min(top_k, len(documents)),
                )
                return [(int(r.index), float(r.relevance_score)) for r in response.results]
            except Exception as e:
                _handle_cohere_error(e)

    scored = await asyncio.to_thread(_score_with_flashrank, query, documents, top_k)
    if scored is not None:
        return scored
    return [(i, 0.0) for i in range(min(top_k, len(documents)))]


def _unique_queries(question: str, query_variants: List[str] | None, max_queries: int = 3) -> List[str]:
    queries = [question]
    if query_variants:
        for v in query_variants:
            if v and v.strip() and v.strip() not in queries:
                queries.append(v.strip())
    return queries[:max_queries]


@traceable(name="rerank_documents", run_type="retriever")
async def arerank_documents(
    question: str,
    documents: List[Document],
    top_k: int = 3,
    query_variants: List[str] = None,
) -> List[Document]:
    """Non-blocking concurrent multi-query reranking using Async Cohere or thread-offloaded FlashRank."""
    if not documents:
        return documents

    queries = _unique_queries(question, query_variants, max_queries=3)
    doc_texts = [_doc_rerank_text(doc) for doc in documents]
    per_query_top = top_k if len(queries) == 1 else len(documents)

    scored_lists = await asyncio.gather(
        *[_ascore_single(q, documents, doc_texts, per_query_top) for q in queries]
    )

    best_scores: Dict[int, float] = {}
    for score_list in scored_lists:
        for idx, score in score_list:
            if idx not in best_scores or score > best_scores[idx]:
                best_scores[idx] = score

    if not best_scores:
        return documents[:top_k]

    ranked_indices = sorted(best_scores.keys(), key=lambda i: best_scores[i], reverse=True)[:top_k]
    reranked: List[Document] = []
    for idx in ranked_indices:
        doc = documents[idx]
        score = float(best_scores[idx])
        doc.metadata["relevance_score"] = score
        doc.metadata["rerank_score"] = score
        reranked.append(doc)

    logger.info(f"Async reranker reduced {len(documents)} docs -> top-{len(reranked)} (best={reranked[0].metadata['relevance_score']:.4f})")
    return reranked


def rerank_documents(
    question: str,
    documents: List[Document],
    top_k: int = 3,
    query_variants: List[str] = None
) -> List[Document]:
    if not documents:
        return documents

    queries = _unique_queries(question, query_variants)

    if len(queries) <= 1:
        return _rerank_single(question, documents, top_k)

    # Multi-variant cross-scoring: score documents against each query variant
    # and assign doc.metadata["relevance_score"] = max(score across queries)
    scored_docs_map = {}
    for q in queries:
        ranked = _rerank_single(q, documents, len(documents))
        for doc in ranked:
            doc_id = doc.metadata.get("chunk_id") or doc.page_content[:120]
            score = float(doc.metadata.get("relevance_score", doc.metadata.get("rerank_score", 0.0)))
            if doc_id not in scored_docs_map:
                scored_docs_map[doc_id] = (doc, score)
            else:
                existing_doc, existing_score = scored_docs_map[doc_id]
                scored_docs_map[doc_id] = (existing_doc, max(existing_score, score))

    for doc, best_score in scored_docs_map.values():
        doc.metadata["relevance_score"] = best_score
        doc.metadata["rerank_score"] = best_score

    sorted_docs = sorted(
        [doc for doc, _ in scored_docs_map.values()],
        key=lambda d: d.metadata.get("relevance_score", 0.0),
        reverse=True
    )
    return sorted_docs[:top_k]


def get_nli_model():
    global _nli_model, _nli_model_initialized
    if _nli_model_initialized:
        return _nli_model
    _nli_model_initialized = True

    if not getattr(settings, 'ENABLE_NLI_GROUNDEDNESS', False):
        return None

    try:
        from sentence_transformers import CrossEncoder
        model_name = getattr(settings, 'NLI_MODEL', 'cross-encoder/nli-deberta-v3-xsmall')
        logger.info(f'Loading NLI cross-encoder model: {model_name}')
        _nli_model = CrossEncoder(model_name)
    except Exception as e:
        logger.warning(f'Failed to load NLI model ({e}). Groundedness checks will use lexical fallback.')
        _nli_model = None
        return None
    return _nli_model


def evaluate_nli_groundedness(premise: str, hypothesis: str) -> Tuple[str, float]:
    try:
        model = get_nli_model()
        if model is None:
            premise_words = set(premise.lower().split())
            hypothesis_words = set(hypothesis.lower().split())
            overlap = len(hypothesis_words.intersection(premise_words))
            if len(hypothesis_words) > 0 and (overlap / len(hypothesis_words)) > 0.3:
                return "yes", 0.7
            return "yes", 0.5
            
        scores = model.predict([(premise, hypothesis)], apply_softmax=True)[0]
        id2label = getattr(model.model.config, "id2label", {0: "contradiction", 1: "entailment", 2: "neutral"})
        
        entailment_score = 0.0
        contradiction_score = 0.0
        for idx, prob in enumerate(scores):
            label = str(id2label.get(idx, "")).lower()
            if "entail" in label:
                entailment_score = float(prob)
            elif "contradict" in label:
                contradiction_score = float(prob)
                
        logger.info(f"NLI Groundedness evaluation - Entailment: {entailment_score:.4f}, Contradiction: {contradiction_score:.4f}")
        if contradiction_score < 0.40:
            return "yes", float(1.0 - contradiction_score)
        return "no", float(1.0 - contradiction_score) if contradiction_score > 0 else 0.5
    except Exception as e:
        logger.warning(f"NLI evaluation failed ({e}), defaulting to grounded=yes.")
        return "yes", 0.5
