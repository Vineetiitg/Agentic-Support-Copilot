import asyncio
import json
import time
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.auth.models import UserContext
from app.auth.security import resolve_user_optional, resolve_user
from app.core.config import settings
from app.core.errors import CopilotError
from app.core.logging import logger
from app.core.queue import get_redis_client
from app.engine.memory import add_session_message
from app.graph.workflow import compile_workflow
from app.guardrails.input import async_enforce_rate_limit, validate_query, check_llama_guard
from app.guardrails.output import StreamingOutputSanitizer, redact_sensitive_data, sanitize_model_output
from app.guardrails.validators import DetectPromptInjection
from app.models.schemas import ChatRequest, ChatResponse, FeedbackRequest
from app.observability.metrics import RequestMetrics, log_request_metrics, timed_stage
from app.observability.prometheus import record_chat_outcome, record_chat_ttft
from guardrails import Guard
from app.services.chat_service import check_cache, prepare_chat_context, save_exchange
from app.services.feedback_service import record_feedback

router = APIRouter()
rag_agent = compile_workflow()
input_guard = Guard().use(DetectPromptInjection, on_fail="exception")


def _scrub_chat_inputs(query: str, chat_history: list[dict]) -> tuple[str, list[dict]]:
    """Scrub secrets and PII from user query and history before LLM calls."""
    clean_query = redact_sensitive_data(query)
    clean_history = [
        {**msg, "content": redact_sensitive_data(msg["content"])}
        if isinstance(msg, dict) and isinstance(msg.get("content"), str)
        else msg
        for msg in chat_history
    ]
    return clean_query, clean_history


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest, http_request: Request, user: UserContext = Depends(resolve_user_optional)):
    t_start = time.perf_counter()
    metrics = RequestMetrics()
    await async_enforce_rate_limit(http_request.client.host if http_request.client else user.user_id)
    validate_query(request.query)
    if settings.ENABLE_GUARDRAILS:
        try:
            input_guard.validate(request.query)
            is_safe, reason = await check_llama_guard(request.query)
            if not is_safe:
                raise CopilotError("Query flagged as unsafe by AI safety guardrail.", status_code=400)
        except Exception as e:
            if isinstance(e, CopilotError):
                raise
            raise CopilotError(str(getattr(e, "message", e)), status_code=400)

    enable_web_search = request.enable_web_search if request.enable_web_search is not None else settings.ENABLE_WEB_SEARCH
    clean_query, clean_history = _scrub_chat_inputs(request.query, request.chat_history)
    session_id, chat_history, summary, standalone_query, speculative_docs = await prepare_chat_context(
        user.user_id, request.session_id, clean_query, clean_history
    )

    cached = None if enable_web_search else await check_cache(standalone_query)
    if cached:
        latency_ms = round((time.perf_counter() - t_start) * 1000.0, 1)
        log_request_metrics(metrics, route="/chat (cache hit)", sources=len(cached.get("sources", [])), model="semantic_cache")
        record_chat_outcome("/chat", "semantic_cache", True)
        await save_exchange(
            user.user_id,
            session_id,
            clean_query,
            cached["answer"],
            cached.get("sources", []),
            cached.get("confidence", 0.99),
            cached=True,
            route="semantic_cache",
            latency_ms=latency_ms,
        )
        return ChatResponse(
            query=clean_query,
            answer=cached["answer"],
            sources=cached.get("sources", []),
            confidence=cached.get("confidence", 0.99),
            session_id=session_id,
            cached=True,
            route="semantic_cache",
            latency_ms=latency_ms,
            cross_encoder_score=cached.get("cross_encoder_score"),
            similarity=cached.get("similarity"),
        )

    initial_state = {
        "question": standalone_query,
        "chat_history": chat_history,
        "summary": summary,
        "run_count": 0,
        "documents": speculative_docs,
        "enable_web_search": enable_web_search,
    }
    try:
        with timed_stage(metrics, "rag_workflow"):
            final_state = await rag_agent.ainvoke(initial_state)

        # Check if hallucination occurred (grounded == "no")
        if str(final_state.get("grounded", "yes")).lower() == "no":
            answer = (
                "I do not have verified information in the documentation to answer this question accurately. "
                "Please reach out to our technical support team for assistance."
            )
            sources = []
            confidence = 0.0
            route_name = "guardrail_refusal"
        else:
            answer = sanitize_model_output(final_state.get("generation", "Unable to compile answer."))
            sources = final_state.get("sources", [])
            confidence = final_state.get("confidence_score", 0.0)
            if not sources:
                route_name = "guardrail_refusal"
            elif final_state.get("optimistic_route"):
                route_name = "langgraph_optimistic"
            else:
                route_name = "langgraph_verified"
        
        latency_ms = round((time.perf_counter() - t_start) * 1000.0, 1)
        if answer:
            await save_exchange(
                user.user_id,
                session_id,
                clean_query,
                answer,
                sources,
                confidence,
                cached=False,
                route=route_name,
                latency_ms=latency_ms,
            )
    except Exception as e:
        raise CopilotError(str(e), status_code=500)

    log_request_metrics(metrics, route="/chat", sources=len(sources), model=settings.LLM_MODEL)
    record_chat_outcome("/chat", route_name, False)
    return ChatResponse(
        query=clean_query,
        answer=answer,
        sources=sources,
        confidence=confidence,
        session_id=session_id,
        cached=False,
        route=route_name,
        latency_ms=latency_ms,
    )

@router.post("/chat/feedback")
async def chat_feedback_endpoint(request: FeedbackRequest, user: UserContext = Depends(resolve_user)):
    saved = await record_feedback(
        user_id=user.user_id,
        query=request.query,
        answer=request.answer,
        is_positive=request.is_positive,
        comments=request.comments,
    )
    logger.info("Feedback received", extra={"feedback": request.dict(), "user": user.user_id})
    return {"status": "ok", "message": "Feedback recorded.", "feedback": saved}

@router.post("/chat/stream")
async def chat_stream_endpoint(request: ChatRequest, http_request: Request, user: UserContext = Depends(resolve_user_optional)):
    t_start = time.perf_counter()
    include_meta = http_request.headers.get("X-Include-Meta") == "1"
    await async_enforce_rate_limit(http_request.client.host if http_request.client else user.user_id)
    validate_query(request.query)
    if settings.ENABLE_GUARDRAILS:
        try:
            input_guard.validate(request.query)
            is_safe, reason = await check_llama_guard(request.query)
            if not is_safe:
                raise CopilotError("Query flagged as unsafe by AI safety guardrail.", status_code=400)
        except Exception as e:
            if isinstance(e, CopilotError):
                raise
            raise CopilotError(str(getattr(e, "message", e)), status_code=400)

    enable_web_search = request.enable_web_search if request.enable_web_search is not None else settings.ENABLE_WEB_SEARCH
    clean_query, clean_history = _scrub_chat_inputs(request.query, request.chat_history)
    session_id, chat_history, summary, standalone_query, speculative_docs = await prepare_chat_context(
        user.user_id, request.session_id, clean_query, clean_history
    )

    async def token_generator():
        try:
            metrics = RequestMetrics()
            cached = None if enable_web_search else await check_cache(standalone_query)
            if cached:
                latency_ms = round((time.perf_counter() - t_start) * 1000.0, 1)
                log_request_metrics(metrics, route="/chat/stream (cache hit)", sources=len(cached.get("sources", [])), model="semantic_cache")
                record_chat_ttft("/chat/stream", time.perf_counter() - t_start)
                record_chat_outcome("/chat/stream", "semantic_cache", True)
                yield cached["answer"]
                if include_meta:
                    meta_payload = {
                        "cached": True,
                        "route": "semantic_cache",
                        "confidence": cached.get("confidence", 0.99),
                        "latency_ms": latency_ms,
                        "cross_encoder_score": cached.get("cross_encoder_score"),
                        "similarity": cached.get("similarity"),
                        "sources": cached.get("sources", []),
                    }
                    yield f"\n__COPILOT_META__{json.dumps(meta_payload)}"
                asyncio.create_task(
                    save_exchange(
                        user.user_id,
                        session_id,
                        clean_query,
                        cached["answer"],
                        cached.get("sources", []),
                        cached.get("confidence", 0.99),
                        cached=True,
                        route="semantic_cache",
                        latency_ms=latency_ms,
                    )
                )
                return

            initial_state = {
                "question": standalone_query,
                "chat_history": chat_history,
                "summary": summary,
                "run_count": 0,
                "documents": speculative_docs,
                "enable_web_search": enable_web_search,
            }
            documents = []
            sources_list = []
            grounded_result = "yes"
            optimistic_used = False
            run_count = 1
            confidence_score = 0.95
            has_streamed_tokens = False
            attempt_streamed_tokens = False
            retry_banner_active = False
            streamed_text = ""
            final_generation = ""
            stream_sanitizer = StreamingOutputSanitizer()

            def _emit_prefix(text: str) -> list[str]:
                nonlocal has_streamed_tokens, attempt_streamed_tokens, retry_banner_active
                pieces: list[str] = []
                if retry_banner_active:
                    pieces.append("\n__COPILOT_RESET__")
                    retry_banner_active = False
                if not has_streamed_tokens:
                    record_chat_ttft("/chat/stream", time.perf_counter() - t_start)
                has_streamed_tokens = True
                attempt_streamed_tokens = True
                pieces.append(text)
                return pieces

            with timed_stage(metrics, "rag_workflow_stream"):
                redis = await get_redis_client()
                async for event in rag_agent.astream_events(initial_state, version="v2"):
                    kind = event["event"]
                    node_name = event.get("metadata", {}).get("langgraph_node", "")
                    
                    if kind == "on_chat_model_stream" and node_name == "generate":
                        if await redis.exists(f"session:{session_id}:terminate"):
                            await redis.delete(f"session:{session_id}:terminate")
                            tail = stream_sanitizer.flush()
                            if tail:
                                for piece in _emit_prefix(tail):
                                    yield piece
                            yield "\n\n🛑 **[TERMINATED BY USER: Generation was stopped.]**"
                            asyncio.create_task(add_session_message(user.user_id, session_id, "user", clean_query))
                            asyncio.create_task(add_session_message(user.user_id, session_id, "assistant", sanitize_model_output(streamed_text) + "\n\n🛑 [TERMINATED BY USER]", documents or [], 0.0))
                            return
                        chunk = event["data"]["chunk"]
                        if chunk and getattr(chunk, "content", None):
                            streamed_text += chunk.content
                            safe_chunk = stream_sanitizer.feed(chunk.content)
                            if safe_chunk:
                                for piece in _emit_prefix(safe_chunk):
                                    yield piece
                            
                    elif kind == "on_chain_end":
                        if node_name == "generate":
                            tail = stream_sanitizer.flush()
                            if tail:
                                for piece in _emit_prefix(tail):
                                    yield piece
                        output = event.get("data", {}).get("output")
                        if isinstance(output, dict):
                            if "documents" in output:
                                docs_raw = output["documents"]
                                documents = []
                                for d in docs_raw:
                                    if hasattr(d, "page_content"):
                                        doc_dict = {"source": d.metadata.get("source", "Unknown"), "snippet": d.page_content[:250]}
                                        documents.append(doc_dict)
                                    elif isinstance(d, dict):
                                        documents.append(d)
                            if "sources" in output and isinstance(output["sources"], list):
                                sources_list = output["sources"]
                            if "grounded" in output:
                                grounded_result = output["grounded"]
                            if "optimistic_route" in output and output["optimistic_route"] is not None:
                                optimistic_used = bool(output["optimistic_route"])
                            if "run_count" in output and output["run_count"]:
                                run_count = int(output["run_count"])
                            if "confidence_score" in output and output["confidence_score"] is not None:
                                confidence_score = float(output["confidence_score"])
                            if "generation" in output and isinstance(output["generation"], str) and output["generation"]:
                                final_generation = output["generation"]

                            if (
                                node_name == "evaluate_answer"
                                and str(output.get("grounded", "")).lower() == "no"
                                and run_count < 3
                            ):
                                stream_sanitizer.reset()
                                streamed_text = ""
                                final_generation = ""
                                attempt_streamed_tokens = False
                                retry_banner_active = True
                                yield "\n__COPILOT_RESET__⏳ *Ungrounded draft retracted — retrying with reasoning model...*\n\n"

            tail = stream_sanitizer.flush()
            if tail:
                for piece in _emit_prefix(tail):
                    yield piece

            if not attempt_streamed_tokens:
                stream_sanitizer.reset()
                latency_ms = round((time.perf_counter() - t_start) * 1000.0, 1)
                if final_generation:
                    fallback_msg = sanitize_model_output(final_generation)
                elif not documents:
                    fallback_msg = "I am sorry, no reliable matching documentation was found."
                else:
                    fallback_msg = "I am sorry, I could not generate a response based on the available documentation."
                if retry_banner_active:
                    yield "\n__COPILOT_RESET__"
                    retry_banner_active = False
                if not has_streamed_tokens:
                    record_chat_ttft("/chat/stream", time.perf_counter() - t_start)
                record_chat_outcome("/chat/stream", "guardrail_refusal", False)
                yield fallback_msg
                if include_meta:
                    meta_payload = {
                        "cached": False,
                        "route": "guardrail_refusal",
                        "confidence": 0.0,
                        "latency_ms": latency_ms,
                        "sources": [],
                    }
                    yield f"\n__COPILOT_META__{json.dumps(meta_payload)}"
                asyncio.create_task(
                    save_exchange(
                        user.user_id,
                        session_id,
                        clean_query,
                        fallback_msg,
                        [],
                        0.0,
                        cached=False,
                        route="guardrail_refusal",
                        latency_ms=latency_ms,
                    )
                )
                return

            if str(grounded_result).lower() == "no":
                fallback_msg = (
                    "\n\n🚨 **[CANCELLED: This response was ungrounded/hallucinated and has been retracted.]**\n"
                    "I do not have verified information in the documentation to answer this question accurately. "
                    "Please reach out to our technical support team for assistance."
                )
                record_chat_outcome("/chat/stream", "guardrail_refusal", False)
                yield f"\n__COPILOT_RESET__{fallback_msg.lstrip()}"
                if include_meta:
                    meta_payload = {
                        "cached": False,
                        "route": "guardrail_refusal",
                        "confidence": 0.0,
                        "latency_ms": round((time.perf_counter() - t_start) * 1000.0, 1),
                        "sources": [],
                    }
                    yield f"\n__COPILOT_META__{json.dumps(meta_payload)}"
                asyncio.create_task(save_exchange(user.user_id, session_id, clean_query, fallback_msg, [], 0.0))
                return

            final_sources = sources_list if sources_list else documents
            if not final_sources:
                route_name = "guardrail_refusal"
                final_conf = 0.0
            elif optimistic_used:
                route_name = "langgraph_optimistic"
                final_conf = confidence_score
            else:
                route_name = "langgraph_verified"
                final_conf = confidence_score

            if attempt_streamed_tokens and str(grounded_result).lower() != "no":
                redacted_text = sanitize_model_output(streamed_text)
                stream_latency_ms = round((time.perf_counter() - t_start) * 1000.0, 1)
                asyncio.create_task(
                    save_exchange(
                        user.user_id,
                        session_id,
                        clean_query,
                        redacted_text,
                        final_sources,
                        final_conf,
                        cached=False,
                        route=route_name,
                        latency_ms=stream_latency_ms,
                    )
                )
                if include_meta:
                    meta_payload = {
                        "cached": False,
                        "route": route_name,
                        "confidence": final_conf,
                        "latency_ms": stream_latency_ms,
                        "retries": run_count,
                        "sources": final_sources,
                    }
                    yield f"\n__COPILOT_META__{json.dumps(meta_payload)}"

            record_chat_outcome("/chat/stream", route_name, False)
            log_request_metrics(metrics, route="/chat/stream", sources=len(final_sources), model=settings.LLM_MODEL)
        except Exception as exc:
            logger.error(f"Streaming error: {exc}", exc_info=True)
            if "429" in str(exc) or "Rate limit" in str(exc) or "free-models-per-day" in str(exc):
                yield "\n\n⚠️ **OpenRouter Daily Limit Reached:** You have exhausted the 50 free requests/day limit on OpenRouter. To continue using free models today without rate limits, add $1 (or 10 credits) to your OpenRouter account, or try again tomorrow when the limit resets."
            else:
                yield f"\n\n⚠️ **Error generating response:** {exc}"

    return StreamingResponse(token_generator(), media_type="text/event-stream")
