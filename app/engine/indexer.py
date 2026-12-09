import hashlib
import math
import re
import threading
from typing import Sequence

from langchain_community.embeddings import FastEmbedEmbeddings
from langchain_core.embeddings import Embeddings
from langchain_qdrant import FastEmbedSparse, QdrantVectorStore, RetrievalMode, SparseEmbeddings
from qdrant_client import models
from qdrant_client.http.models import SparseVector

from app.core.config import settings
from app.core.dependencies import get_qdrant_client
from app.core.logging import logger

SPARSE_VECTOR_NAME = getattr(QdrantVectorStore, "SPARSE_VECTOR_NAME", "langchain-sparse")


class FallbackEmbeddings(Embeddings):
    """Lightweight deterministic embeddings used when FastEmbed cannot initialize."""

    def __init__(self, dimension: int = 384):
        self.dimension = dimension

    def _tokenize(self, text: str) -> list[str]:
        return re.findall(r"\b[a-z0-9]+\b", (text or '').lower())

    def _embed_text(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        tokens = self._tokenize(text)
        if not tokens:
            return vector

        for token in tokens:
            bucket = int(hashlib.sha256(token.encode('utf-8')).hexdigest(), 16) % self.dimension
            vector[bucket] += 1.0

        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            return vector
        return [value / norm for value in vector]

    def embed_query(self, text: str) -> list[float]:
        return self._embed_text(text)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed_text(text) for text in texts]


class FallbackSparseEmbeddings(SparseEmbeddings):
    """Deterministic lexical sparse embeddings used when FastEmbedSparse fails to load."""

    def __init__(self, vocab_size: int = 65536):
        self.vocab_size = vocab_size

    def _embed_text(self, text: str) -> SparseVector:
        tokens = re.findall(r"\b[a-z0-9_./-]+\b", (text or "").lower())
        if not tokens:
            return SparseVector(indices=[], values=[])
        counts: dict[int, float] = {}
        for token in tokens:
            idx = int(hashlib.sha256(token.encode("utf-8")).hexdigest(), 16) % self.vocab_size
            counts[idx] = counts.get(idx, 0.0) + 1.0
        sorted_items = sorted(counts.items())
        return SparseVector(
            indices=[idx for idx, _ in sorted_items],
            values=[val for _, val in sorted_items],
        )

    def embed_documents(self, texts: Sequence[str]) -> list[SparseVector]:
        return [self._embed_text(text) for text in texts]

    def embed_query(self, text: str) -> SparseVector:
        return self._embed_text(text)


def retrieval_mode() -> RetrievalMode:
    mode = settings.RETRIEVAL_MODE.lower()
    if mode == "dense":
        return RetrievalMode.DENSE
    if mode == "sparse":
        return RetrievalMode.SPARSE
    return RetrievalMode.HYBRID


_dense_embedder = None
_sparse_embedder = None
_vector_store_cache: dict[tuple[int, str, RetrievalMode], QdrantVectorStore] = {}
_store_lock = threading.Lock()


def invalidate_vector_store_cache() -> None:
    """Clear cached QdrantVectorStore instances when collections are reset or recreated."""
    with _store_lock:
        _vector_store_cache.clear()


def dense_embeddings():
    global _dense_embedder
    if _dense_embedder is None:
        import os
        cache_dir = "/app/data/fastembed_cache" if os.path.exists("/app") else "./data/fastembed_cache"
        os.makedirs(cache_dir, exist_ok=True)
        try:
            _dense_embedder = FastEmbedEmbeddings(model_name=settings.DENSE_EMBEDDING_MODEL, cache_dir=cache_dir)
        except Exception as exc:
            logger.warning(f"FastEmbed dense model initialization failed; using fallback embedding generator: {exc}")
            _dense_embedder = FallbackEmbeddings()
    return _dense_embedder


def sparse_embeddings():
    global _sparse_embedder
    if _sparse_embedder is None:
        import os
        cache_dir = "/app/data/fastembed_cache" if os.path.exists("/app") else "./data/fastembed_cache"
        os.makedirs(cache_dir, exist_ok=True)
        try:
            _sparse_embedder = FastEmbedSparse(model_name=settings.SPARSE_EMBEDDING_MODEL, cache_dir=cache_dir)
        except Exception as exc:
            logger.warning(f"FastEmbed sparse model initialization failed; using lexical sparse fallback: {exc}")
            _sparse_embedder = FallbackSparseEmbeddings()
    return _sparse_embedder


def collection_exists() -> bool:
    client = get_qdrant_client()
    return any(collection.name == settings.COLLECTION_NAME for collection in client.get_collections().collections)


def _resolve_effective_mode(client, requested_mode: RetrievalMode) -> RetrievalMode:
    """Fall back to dense search if an existing collection was indexed without sparse vectors."""
    if requested_mode == RetrievalMode.DENSE:
        return RetrievalMode.DENSE
    try:
        info = client.get_collection(collection_name=settings.COLLECTION_NAME)
        sparse_cfg = getattr(info.config.params, "sparse_vectors", None) or {}
        if SPARSE_VECTOR_NAME not in sparse_cfg:
            logger.warning(
                f"Collection '{settings.COLLECTION_NAME}' lacks sparse vector '{SPARSE_VECTOR_NAME}'. "
                f"Falling back to dense retrieval until documents are re-ingested with --force."
            )
            return RetrievalMode.DENSE
    except Exception as exc:
        logger.debug(f"Could not inspect collection sparse config ({exc}); using requested mode {requested_mode}.")
    return requested_mode


def open_vector_store(validate_collection_config: bool = True) -> QdrantVectorStore:
    client = get_qdrant_client()
    requested_mode = retrieval_mode()
    cache_key = (id(client), settings.COLLECTION_NAME, requested_mode)

    with _store_lock:
        cached_store = _vector_store_cache.get(cache_key)
        if cached_store is not None:
            return cached_store

    if not collection_exists():
        from langchain_core.documents import Document
        index_documents([Document(page_content="Welcome to Support Docs Copilot knowledge base.", metadata={"doc_id": "init"})], force_recreate=True)

    effective_mode = _resolve_effective_mode(client, requested_mode)
    store = QdrantVectorStore(
        client=client,
        collection_name=settings.COLLECTION_NAME,
        embedding=dense_embeddings(),
        sparse_embedding=sparse_embeddings() if effective_mode != RetrievalMode.DENSE else None,
        sparse_vector_name=SPARSE_VECTOR_NAME,
        retrieval_mode=effective_mode,
        validate_collection_config=validate_collection_config,
    )
    with _store_lock:
        _vector_store_cache[cache_key] = store
    return store


def index_documents(documents, force_recreate: bool = False) -> None:
    client = get_qdrant_client()
    if force_recreate and collection_exists():
        client.delete_collection(settings.COLLECTION_NAME)
        invalidate_vector_store_cache()

    if not collection_exists():
        mode = retrieval_mode()
        dense_dim = 384
        try:
            sample_vec = dense_embeddings().embed_query("test")
            dense_dim = len(sample_vec)
        except Exception:
            dense_dim = 384
        vectors_config = models.VectorParams(size=dense_dim, distance=models.Distance.COSINE)
        sparse_config = None
        if mode in (RetrievalMode.SPARSE, RetrievalMode.HYBRID):
            sparse_config = {SPARSE_VECTOR_NAME: models.SparseVectorParams()}
        client.create_collection(
            collection_name=settings.COLLECTION_NAME,
            vectors_config=vectors_config,
            sparse_vectors_config=sparse_config,
        )
        invalidate_vector_store_cache()

    mode = _resolve_effective_mode(client, retrieval_mode())
    store = QdrantVectorStore(
        client=client,
        collection_name=settings.COLLECTION_NAME,
        embedding=dense_embeddings(),
        sparse_embedding=sparse_embeddings() if mode != RetrievalMode.DENSE else None,
        sparse_vector_name=SPARSE_VECTOR_NAME,
        retrieval_mode=mode,
        validate_collection_config=False,
    )
    if documents:
        store.add_documents(documents)


def reset_collection() -> None:
    invalidate_vector_store_cache()
    if collection_exists():
        client = get_qdrant_client()
        client.delete_collection(settings.COLLECTION_NAME)


def delete_document(doc_id: str) -> None:
    client = get_qdrant_client()
    if not collection_exists():
        return
    client.delete(
        collection_name=settings.COLLECTION_NAME,
        points_selector=models.FilterSelector(
            filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="metadata.doc_id",
                        match=models.MatchValue(value=doc_id),
                    )
                ]
            )
        ),
    )
