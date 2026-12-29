"""Shared test fixtures for the Agentic Support Copilot test suite."""
import os
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

IS_E2E = os.getenv("RUN_E2E") == "1"

# Ensure tracing and web search are isolated for tests
os.environ.setdefault("OPENROUTER_API_KEY", "test-key-not-real")
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["ENABLE_WEB_SEARCH"] = "false"

if not IS_E2E:
    os.environ.setdefault("AUTH_ENABLED", "false")
    os.environ.setdefault("REDIS_URL", "")
    os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./.pytest_cache/test_copilot.db"
    os.environ["QDRANT_URL"] = ""
    os.environ["QDRANT_LOCATION"] = ":memory:"


@pytest.fixture(autouse=True)
def reset_qdrant_client():
    """Reset the shared Qdrant client before and after each test."""
    from app.core.config import settings
    import app.core.dependencies as deps
    import app.engine.indexer as indexer
    import app.engine.user_memory as user_mem

    if IS_E2E:
        with deps._client_lock:
            deps._qdrant_client = None
        indexer.invalidate_vector_store_cache()
        user_mem._collection_exists = False
        user_mem._profile_store = None
        user_mem._profile_store_client_id = None

        yield

        with deps._client_lock:
            deps._qdrant_client = None
        indexer.invalidate_vector_store_cache()
        user_mem._collection_exists = False
        user_mem._profile_store = None
        user_mem._profile_store_client_id = None
        return

    # Force memory mode and isolated settings for unit tests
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


@pytest_asyncio.fixture
async def e2e_async_cleanup():
    """Ensure Redis/Arq pools, SQLAlchemy engines, and Qdrant clients reset between async E2E tests."""
    from app.auth.database import reset_db_cache
    import app.core.dependencies as deps
    from app.core.queue import close_queue_connections
    import app.engine.indexer as indexer

    await close_queue_connections()
    await reset_db_cache()
    with deps._client_lock:
        deps._qdrant_client = None
    indexer.invalidate_vector_store_cache()

    yield

    await close_queue_connections()
    await reset_db_cache()
    with deps._client_lock:
        deps._qdrant_client = None
    indexer.invalidate_vector_store_cache()


def pytest_collection_modifyitems(items):
    """Automatically attach async connection cleanup to async @pytest.mark.e2e tests in E2E runs."""
    if not IS_E2E:
        return
    for item in items:
        if item.get_closest_marker("e2e") and item.get_closest_marker("asyncio"):
            if "e2e_async_cleanup" not in item.fixturenames:
                item.fixturenames.append("e2e_async_cleanup")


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
