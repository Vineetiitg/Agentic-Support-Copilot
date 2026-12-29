"""Unit tests covering web search routing, latency optimizations, and retrieval fixes."""
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.documents import Document

from app.core.config import settings
from app.engine.chunking import chunk_documents
from app.engine.indexer import FallbackEmbeddings
from app.engine.query_transform import (
    condense_query,
    is_greeting_or_chitchat,
    is_ood_query,
    is_semantic_ood,
    needs_condensation,
)
from app.engine.reranker import _doc_rerank_text, _should_use_cohere, arerank_documents, rerank_with_flashrank
from app.engine.retriever import retrieve_documents
from app.engine.semantic_cache import _cache_key, batch_set_cached_answers, get_cache_verifier, verify_cache_match
from app.graph.workflow import (
    STATIC_OOD_REFUSAL,
    compile_workflow,
    decide_to_generate,
    generate,
    grade_documents,
    is_refusal_generation,
    retrieve,
    web_search,
)
from app.services.chat_service import save_exchange


@pytest.mark.asyncio
async def test_decide_to_generate_routes_to_tavily_even_for_ood_when_enabled(monkeypatch):
    monkeypatch.setattr(settings, "TAVILY_API_KEY", "tvly-test-key")
    state = {
        "question": "Who is the Prime Minister of France?",
        "documents": [],
        "enable_web_search": True,
        "web_searched": False,
    }
    route = await decide_to_generate(state)
    assert route == "tavily_fallback"


@pytest.mark.asyncio
async def test_decide_to_generate_skips_tavily_for_greetings(monkeypatch):
    monkeypatch.setattr(settings, "TAVILY_API_KEY", "tvly-test-key")
    state = {
        "question": "HELLO!",
        "documents": [],
        "enable_web_search": True,
        "web_searched": False,
    }
    route = await decide_to_generate(state)
    assert route == "relevant_or_refusal"


@pytest.mark.asyncio
async def test_decide_to_generate_skips_tavily_when_disabled(monkeypatch):
    monkeypatch.setattr(settings, "TAVILY_API_KEY", "tvly-test-key")
    state = {
        "question": "What is a stack data structure in C++?",
        "documents": [],
        "enable_web_search": False,
        "web_searched": False,
    }
    route = await decide_to_generate(state)
    assert route == "relevant_or_refusal"


@pytest.mark.asyncio
async def test_web_search_uses_async_tavily_and_returns_urls(monkeypatch):
    monkeypatch.setattr(settings, "TAVILY_API_KEY", "tvly-test-key")
    mock_client = MagicMock()
    mock_client.search = AsyncMock(
        return_value={
            "results": [
                {
                    "url": "https://example.com/stack-cpp",
                    "title": "Stack in C++",
                    "content": "A stack is a LIFO data structure.",
                }
            ]
        }
    )
    with patch("tavily.AsyncTavilyClient", return_value=mock_client):
        result = await web_search({"question": "What is a stack in C++?"})

    assert result["web_searched"] is True
    assert len(result["documents"]) == 1
    assert result["sources"][0]["source"] == "https://example.com/stack-cpp"
    assert result["documents"][0].metadata["doc_id"].startswith("web-")


@pytest.mark.asyncio
async def test_generate_with_web_results_does_not_include_product_only_refusal_prompt():
    captured_prompts = []

    class FakeLLM:
        async def ainvoke(self, prompt_val):
            captured_prompts.append(str(prompt_val))
            msg = MagicMock()
            msg.content = "A stack is a LIFO container (https://example.com/stack-cpp)."
            return msg

    with patch("app.graph.workflow.get_fast_llm", return_value=FakeLLM()):
        # RunnableSequence wraps prompt | llm; patch PromptTemplate.__or__ directly for inspection
        mock_response = MagicMock()
        mock_response.content = "A stack is a LIFO container (https://example.com/stack-cpp)."
        mock_chain = AsyncMock()
        mock_chain.ainvoke.return_value = mock_response

        with patch("app.graph.workflow.PromptTemplate") as mock_pt:
            mock_instance = MagicMock()
            mock_instance.__or__.return_value = mock_chain
            def capture_template(template, input_variables):
                captured_prompts.append(template)
                return mock_instance
            mock_pt.side_effect = capture_template

            out = await generate(
                {
                    "question": "What is a stack in C++?",
                    "documents": [
                        Document(
                            page_content="A stack is a LIFO data structure.",
                            metadata={"source": "https://example.com/stack-cpp"},
                        )
                    ],
                    "chat_history": [],
                    "summary": "",
                    "run_count": 0,
                    "web_searched": True,
                }
            )

    assert captured_prompts
    assert "strictly a customer support copilot for our product" not in captured_prompts[0].lower()
    assert len(out["sources"]) == 1
    assert out["sources"][0]["source"] == "https://example.com/stack-cpp"


@pytest.mark.asyncio
async def test_grade_documents_disables_low_fallback_when_web_search_enabled():
    weak_doc = Document(
        page_content="Reset password in Settings.",
        metadata={"source": "auth_guide.txt", "relevance_score": 0.05},
    )
    with patch("app.graph.workflow.arerank_documents", new=AsyncMock(return_value=[weak_doc])):
        res_ws_on = await grade_documents(
            {"question": "Who is PM Modi?", "documents": [weak_doc], "enable_web_search": True}
        )
        res_ws_off = await grade_documents(
            {"question": "Who is PM Modi?", "documents": [weak_doc], "enable_web_search": False}
        )

    assert res_ws_on["documents"] == []
    assert len(res_ws_off["documents"]) == 1


def test_flashrank_does_not_inflate_irrelevant_scores_to_one():
    docs = [
        Document(page_content="Unrelated chunk A", metadata={"source": "a.txt"}),
        Document(page_content="Unrelated chunk B", metadata={"source": "b.txt"}),
    ]
    mock_client = MagicMock()
    mock_client.rerank.return_value = [
        {"id": "0", "score": 0.00015},
        {"id": "1", "score": 0.00010},
    ]
    with patch("app.engine.reranker.get_flashrank_client", return_value=mock_client):
        ranked = rerank_with_flashrank("Prime Minister of France", docs, top_k=2)

    assert ranked[0].metadata["relevance_score"] < 0.01
    assert ranked[0].metadata["relevance_score"] == pytest.approx(0.00015)


def test_doc_rerank_text_and_chunking_include_source_metadata():
    raw = Document(
        page_content="# How do I authenticate?\nUse POST /auth/login.",
        metadata={"source": "rest_endpoints_guide.md"},
    )
    chunks = chunk_documents([raw])
    assert "[Document: rest_endpoints_guide.md" in chunks[0].page_content

    bare_doc = Document(page_content="Use POST /auth/login.", metadata={"source": "rest_endpoints_guide.md"})
    assert "[Source: rest_endpoints_guide.md]" in _doc_rerank_text(bare_doc)


@pytest.mark.asyncio
async def test_arerank_documents_runs_without_mutating_wrong_scores():
    docs = [
        Document(page_content="JWT auth via /auth/login", metadata={"source": "rest_endpoints_guide.md"}),
        Document(page_content="Upload formats PDF, DOCX", metadata={"source": "api_docs.md"}),
    ]
    mock_resp = MagicMock()
    r0 = MagicMock(index=0, relevance_score=0.91)
    r1 = MagicMock(index=1, relevance_score=0.12)
    mock_resp.results = [r0, r1]

    mock_async_cohere = MagicMock()
    mock_async_cohere.rerank = AsyncMock(return_value=mock_resp)

    with patch("app.engine.reranker._should_use_cohere", return_value=True), patch(
        "app.engine.reranker.get_async_cohere_client", return_value=mock_async_cohere
    ):
        ranked = await arerank_documents("How to auth?", docs, top_k=2, query_variants=["API auth"])

    assert ranked[0].metadata["source"] == "rest_endpoints_guide.md"
    assert ranked[0].metadata["relevance_score"] == pytest.approx(0.91)


@pytest.mark.asyncio
async def test_greeting_skips_retrieval_and_condensation():
    assert is_greeting_or_chitchat("HELLO!") is True
    assert is_greeting_or_chitchat("How do I reset my password?") is False

    history = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]
    assert needs_condensation("What are the available REST endpoints?", history) is False
    assert needs_condensation("Tell me more about it", history) is True

    out = await retrieve({"question": "Hello!", "chat_history": [], "run_count": 0})
    assert out["documents"] == []
    assert out["optimistic_route"] is False

    docs = await retrieve_documents("Hello!")
    assert docs == []


@pytest.mark.asyncio
async def test_condense_query_strips_standalone_prefix():
    history = [{"role": "user", "content": "Auth"}, {"role": "assistant", "content": "Use JWT"}]
    mock_response = MagicMock()
    mock_response.content = "Standalone Query: How does JWT auth work?"
    mock_chain = AsyncMock()
    mock_chain.ainvoke.return_value = mock_response
    mock_prompt = MagicMock()
    mock_prompt.__or__.return_value = mock_chain

    with patch("app.engine.query_transform.ChatOpenAI") as mock_llm, patch(
        "app.engine.query_transform.PromptTemplate", return_value=mock_prompt
    ):
        mock_llm.return_value = MagicMock()
        condensed = await condense_query("How does it work?", history)

    assert condensed == "How does JWT auth work?"


@pytest.mark.asyncio
async def test_retrieve_documents_fetches_explicitly_named_source_file():
    target_doc = Document(
        page_content="[Document: rest_endpoints_guide.md]\nUse POST /auth/login.",
        metadata={"source": "rest_endpoints_guide.md", "doc_id": "d1"},
    )
    with patch("app.engine.retriever.open_vector_store", return_value=MagicMock()), patch(
        "app.engine.retriever._search_single_query", new=AsyncMock(return_value=[])
    ), patch(
        "app.engine.retriever._fetch_mentioned_source_docs_sync", return_value=[(target_doc, 0.92)]
    ):
        docs, variants = await retrieve_documents(
            "Can you summarize the rest_endpoints_guide.md file?", return_variants=True
        )

    assert len(docs) == 1
    assert docs[0].metadata["source"] == "rest_endpoints_guide.md"
    assert variants == ["Can you summarize the rest_endpoints_guide.md file?"]


@pytest.mark.asyncio
async def test_semantic_cache_key_deterministic_and_cache_hit_does_not_rewrite():
    assert _cache_key("  Reset Password ") == _cache_key("reset password")

    with patch("app.services.chat_service.set_cached_answer", new=AsyncMock()) as mock_set, patch(
        "app.services.chat_service.add_session_message", new=AsyncMock()
    ):
        await save_exchange(
            "u1",
            "s1",
            "Reset password?",
            "Click Forgot Password.",
            [{"source": "auth_guide.txt", "snippet": "Click Forgot Password"}],
            0.99,
            cached=True,
            route="semantic_cache",
            latency_ms=25.0,
        )
    mock_set.assert_not_awaited()


@pytest.mark.asyncio
async def test_batch_set_cached_answers_skips_existing_keys():
    mock_redis = AsyncMock()
    mock_redis.mget = AsyncMock(return_value=[json.dumps({"query": "Q1"}), None])
    mock_pipe = MagicMock()
    mock_pipe.setex = MagicMock()
    mock_pipe.execute = AsyncMock(return_value=[True])
    mock_redis.pipeline = MagicMock(return_value=mock_pipe)

    mock_embedder = MagicMock()
    mock_embedder.embed_documents.return_value = [[0.1, 0.2]]

    with patch("app.engine.semantic_cache.get_redis_client", return_value=mock_redis), patch(
        "app.engine.semantic_cache.dense_embeddings", return_value=mock_embedder
    ):
        seeded = await batch_set_cached_answers(
            [
                {"query": "Q1", "answer": "A1", "sources": []},
                {"query": "Q2", "answer": "A2", "sources": []},
            ]
        )

    assert seeded == 1
    mock_embedder.embed_documents.assert_called_once_with(["Q2"])
    mock_pipe.setex.assert_called_once()


@pytest.mark.asyncio
async def test_tier_b_lightweight_mode_never_loads_pytorch_cross_encoder():
    assert settings.CACHE_VERIFIER_MODE == "lightweight"
    assert get_cache_verifier() is None

    ok_paraphrase, s1 = await verify_cache_match("How can I change my password?", "How do I reset my password?")
    assert ok_paraphrase is True and s1 >= 0.75

    ok_bleed, s2 = await verify_cache_match("What is the rate limit for the Enterprise plan?", "What is the default rate limit?")
    assert ok_bleed is False and s2 < 0.75


@pytest.mark.asyncio
async def test_static_ood_refusal_skips_llm_when_web_search_off():
    agent = compile_workflow()
    with patch("app.graph.workflow.get_fast_llm") as mock_fast_llm:
        state = await agent.ainvoke(
            {
                "question": "Give me a chocolate cake recipe",
                "chat_history": [],
                "run_count": 0,
                "enable_web_search": False,
            }
        )

    mock_fast_llm.assert_not_called()
    assert state["generation"] == STATIC_OOD_REFUSAL
    assert state["sources"] == []
    assert state["documents"] == []


def test_default_reranker_provider_is_flashrank_even_with_cohere_key(monkeypatch):
    assert settings.RERANKER_PROVIDER == "flashrank"
    monkeypatch.setattr(settings, "COHERE_API_KEY", "test-cohere-key")
    assert _should_use_cohere() is False

    monkeypatch.setattr(settings, "RERANKER_PROVIDER", "auto")
    assert _should_use_cohere() is True


@pytest.mark.asyncio
async def test_is_refusal_generation_catches_uncited_missing_doc_and_preserves_cited_negations():
    uncited = "The documentation does not specify a guaranteed uptime SLA percentage for GitLab Dedicated."
    assert is_refusal_generation(uncited) is True

    cited_negation = (
        "The documentation defines Error Code 404. Error Code 500 is not specified in the documentation. "
        "[doc_id: sample_error.txt]"
    )
    assert is_refusal_generation(cited_negation) is False

    mock_response = MagicMock()
    mock_response.content = uncited
    mock_chain = AsyncMock()
    mock_chain.ainvoke.return_value = mock_response
    mock_prompt = MagicMock()
    mock_prompt.__or__.return_value = mock_chain

    with patch("app.graph.workflow.PromptTemplate", return_value=mock_prompt), patch(
        "app.graph.workflow.get_fast_llm", return_value=MagicMock()
    ):
        result = await generate(
            {
                "question": "What is the guaranteed uptime SLA percentage for GitLab Dedicated?",
                "documents": [
                    Document(
                        page_content="GitLab Dedicated offering overview.",
                        metadata={"source": "gitlab_custom_roles.md", "doc_id": "d1"},
                    )
                ],
                "chat_history": [],
                "run_count": 0,
                "enable_web_search": False,
            }
        )

    assert result["sources"] == []
    assert result["documents"] == []
    assert "does not specify" in result["generation"]


@pytest.mark.asyncio
async def test_semantic_ood_router_and_workflow_fast_refusal(monkeypatch):
    # FallbackEmbeddings in isolated unit tests fails open safely
    with patch("app.engine.indexer.dense_embeddings", return_value=FallbackEmbeddings()):
        assert is_semantic_ood("How do I configure AWS EKS IAM OIDC?") is False

    class FakeSemanticEmbedder:
        def _vec(self, text: str) -> list[float]:
            low = text.lower()
            if any(k in low for k in ("aws eks", "oidc", "stripe", "stock price", "weather", "kafka", "snowflake")):
                return [0.0, 1.0]
            return [1.0, 0.0]

        def embed_documents(self, texts):
            return [self._vec(t) for t in texts]

        def embed_query(self, text: str):
            return self._vec(text)

    fake_emb = FakeSemanticEmbedder()
    assert is_semantic_ood("How do I configure AWS EKS IAM OIDC?", embedder=fake_emb, margin_threshold=-0.04) is True
    assert is_semantic_ood("How do I rotate a GitLab personal access token?", embedder=fake_emb, margin_threshold=-0.04) is False
    assert is_semantic_ood("cant login bro", embedder=fake_emb, margin_threshold=-0.04) is False

    monkeypatch.setattr(settings, "ENABLE_SEMANTIC_OOD_ROUTER", False)
    assert is_semantic_ood("How do I configure AWS EKS IAM OIDC?", embedder=fake_emb, margin_threshold=-0.04) is False
    monkeypatch.setattr(settings, "ENABLE_SEMANTIC_OOD_ROUTER", True)

    agent = compile_workflow()
    with patch("app.engine.indexer.dense_embeddings", return_value=fake_emb), patch(
        "app.graph.workflow.get_fast_llm"
    ) as mock_fast_llm:
        assert is_ood_query("How do I configure AWS EKS IAM OIDC?") is True
        state = await agent.ainvoke(
            {
                "question": "How do I configure AWS EKS IAM OIDC?",
                "chat_history": [],
                "run_count": 0,
                "enable_web_search": False,
            }
        )

    mock_fast_llm.assert_not_called()
    assert state["generation"] == STATIC_OOD_REFUSAL
    assert state["sources"] == []
    assert state["documents"] == []
