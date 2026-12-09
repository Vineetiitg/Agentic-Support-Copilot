"""Shared test fixtures for the Agentic Support Copilot test suite."""
import os
import pytest
from unittest.mock import AsyncMock

# Ensure auth, tracing, and web search are isolated for tests
os.environ.setdefault("AUTH_ENABLED", "false")
os.environ.setdefault("OPENROUTER_API_KEY", "test-key-not-real")
os.environ.setdefault("REDIS_URL", "")
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./.pytest_cache/test_copilot.db"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["ENABLE_WEB_SEARCH"] = "false"
os.environ["QDRANT_URL"] = ""
os.environ["QDRANT_LOCATION"] = ":memory:"


@pytest.fixture(autouse=True)
def reset_qdrant_client():
    """Reset the shared Qdrant client before and after each test."""
    from app.core.config import settings
    import app.core.dependencies as deps
    import app.engine.indexer as indexer
    import app.engine.user_memory as user_mem

    # Force memory mode and isolated settings for tests
    settings.QDRANT_URL = ""
    settings.QDRANT_LOCATION = ":memory:"
    settings.ENABLE_WEB_SEARCH = False
    settings.LANGCHAIN_TRACING_V2 = False

    with deps._client_lock:
        deps._qdrant_client = None
    indexer.invalidate_vector_store_cache()

    # Reset collection existence flags
    user_mem._collection_exists = False
    user_mem._profile_store = None
    user_mem._profile_store_client_id = None

    # Initialize collections for tests
    from langchain_core.documents import Document
    client = deps.get_qdrant_client()

    # Initialize support_docs collection if needed
    if not any(c.name == settings.COLLECTION_NAME for c in client.get_collections().collections):
        indexer.index_documents([Document(page_content="Test document", metadata={"doc_id": "test"})])

    # Initialize user_profiles collection if needed
    if not any(c.name == "user_profiles" for c in client.get_collections().collections):
        from langchain_qdrant import QdrantVectorStore
        QdrantVectorStore.from_documents(
            [Document(page_content="User profile initialized.", metadata={"user_id": "init"})],
            embedding=user_mem.dense_embeddings(),
            collection_name="user_profiles",
            path=settings.QDRANT_LOCATION,
        )

    yield

    with deps._client_lock:
        deps._qdrant_client = None
    indexer.invalidate_vector_store_cache()
    user_mem._collection_exists = False
    user_mem._profile_store = None
    user_mem._profile_store_client_id = None


@pytest.fixture
def test_client():
    """Create a FastAPI TestClient with auth disabled."""
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


@pytest.fixture
def admin_headers():
    """Generate admin JWT headers for protected endpoints."""
    from app.auth.security import create_access_token
    token = create_access_token(data={"sub": "admin", "role": "admin"})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def user_headers():
    """Generate regular user JWT headers."""
    from app.auth.security import create_access_token
    token = create_access_token(data={"sub": "testuser", "role": "user"})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def mock_redis():
    """Mock Redis client for tests that don't need real Redis."""
    mock = AsyncMock()
    mock.get.return_value = None
    mock.set.return_value = True
    mock.setex.return_value = True
    mock.keys.return_value = []
    mock.scan.return_value = (0, [])
    mock.exists.return_value = False
    mock.pipeline.return_value = mock
    mock.execute.return_value = [0, True, 0, True]
    return mock
