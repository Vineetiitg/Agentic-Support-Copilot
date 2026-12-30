# Deterministic Secret & Structured PII Scrubbing Design

**Date:** 2026-12-27  
**Size:** Small change (focused on `app/guardrails/output.py`, `app/core/config.py`, `app/routers/chat.py`, `app/engine/ingestion.py`, `app/engine/context_builder.py`, `app/services/chat_service.py`, `app/graph/workflow.py`, tests, and Tier 3 docs)

## Intent & Why
`ENABLE_PRESIDIO=True` is configured in `app/core/config.py` and advertised in `README.md`, yet `presidio-analyzer`, `presidio-anonymizer`, and `spacy` are missing from `requirements.txt`. At runtime, `_get_presidio_engines()` silently catches `ImportError` and falls back to 7 basic regexes. Installing Presidio/spaCy is unsafe on the production 1 GB `t2.micro` instance due to RAM exhaustion and swapping.

The goal is to replace the dead Presidio claim with a hardened, zero-RAM deterministic scrubber for credentials and structured PII applied **before the LLM sees any text** (user inputs, history/memory, ingested documents, retrieved chunks, and Tavily web search results) alongside lightweight post-generation scrubbing—protecting upstream LLM calls, LangSmith traces, shared cache/DB storage, and user responses without delaying live SSE streaming.

## Goals, Non-Goals & Anti-Goals
- **Goals:**
  - Remove the dead Presidio code path and update Tier 3 documentation (`README.md`, `docs/images/system_architecture.mmd`) to match actual runtime behavior.
  - Expand deterministic regex scrubbing for common secrets/tokens and add Luhn validation for credit cards to avoid false positives on numeric IDs.
  - Preserve official documented support contacts (such as `support@example.com` and `1-800-555-0199`) via an explicit allowlist.
  - Scrub text **before** sending to OpenRouter/LangSmith: user `query` and client `chat_history`, `summary`/`user_profile`, ingested documents, retrieved chunks in `build_context()`, and Tavily `web_search` results.
  - Keep lightweight zero-delay output scrubbing on `/chat`, `generate()`, and final post-stream DB/cache writes (Option A — no stream holdback buffer so TTFT on short answers stays instant).
- **Non-Goals:**
  - Detecting unstructured NLP entities (person names, street addresses, organizations).
  - Adding an external PII/NER API or AWS Comprehend integration.
  - Adding a stream holdback buffer (Option A avoids buffering live SSE tokens).
  - Modifying unrelated guardrails (CORS, auth/demo credentials, Llama Guard, OOD blocklist, or session authorization).
- **Anti-Goals:**
  - Introducing RAM-heavy dependencies on 1 GB `t2.micro`.
  - Redacting legitimate support contact info in answers to product documentation questions.
  - Delaying time-to-first-token on short streaming answers.
  - Breaking existing `redact_sensitive_data()` behavior verified by `tests/test_guardrails.py`.

## Constraints
- Near-zero RAM overhead (~0 MB; Python stdlib `re` only) and sub-millisecond per-call latency.
- Existing `redact_sensitive_data(text: str) -> str` callers continue working seamlessly.
- Stale `ENABLE_PRESIDIO` env vars in `.env` continue to be ignored safely via `Settings.Config.extra = "ignore"`.

## Approaches Considered
1. **Rejected — Local or Regex-Only Presidio / External NER API:** Local NLP exceeds 1 GB RAM; regex-only Presidio still pulls unnecessary package weight; an external NER API adds latency and quota complexity when only secrets and structured PII are in scope.
2. **Approach 1 (Output-Only + Stream Tail Buffer):** Leaves user-pasted and doc/web secrets exposed in OpenRouter requests and LangSmith traces, and a ~160-char holdback stalls short 100–150 char streaming answers.
3. **Approach 2 + Before-LLM Scrubbing, Option A (Selected):** Applies the hardened zero-RAM scrubber, Luhn check, and contact allowlist **before** the LLM sees user inputs, history/memory, retrieved chunks, or Tavily web search results, while keeping zero-buffer `redact_sensitive_data()` on `/chat`, `generate()`, `/chat/stream` chunks, and final DB/cache persistence to catch any LLM-invented or legacy-memory PII without hurting streaming TTFT.

## Design Overview (Exact Planned Changes)
- **`app/core/config.py`:**
  - Remove `ENABLE_PRESIDIO` and add `ENABLE_PII_REDACTION: bool = True` plus `PII_ALLOWLIST: list[str] = ["support@example.com", "1-800-555-0199"]`.
- **`app/guardrails/output.py`:**
  - Remove `_presidio_analyzer`, `_presidio_anonymizer`, `_presidio_initialized`, `_get_presidio_engines()`, and `use_presidio` branching.
  - Honor `settings.ENABLE_PII_REDACTION` in `redact_sensitive_data(text: str) -> str`.
  - Expand `PII_SECRET_PATTERNS` to mask: OpenAI/OpenRouter (`sk-...`), AWS (`AKIA...`, `ASIA...`), GitHub (`ghp_...`, `github_pat_...`), Tavily (`tvly-...`), LangSmith (`lsv2_...`), Google (`AIza...`), Slack (`xox[baprs]-...`), PEM private key blocks (`-----BEGIN ... PRIVATE KEY-----...-----END ... PRIVATE KEY-----`), credentialed DB/Redis URLs (`postgres(ql)?://user:pass@`, `redis://:pass@`), raw JWTs (`eyJ...`), Bearer tokens, password assignments, emails, phones, and SSNs.
  - Replace the naive 13–16 digit credit-card regex with a Luhn-verified card scrubber before replacing with `[REDACTED_CC]`.
  - Apply `settings.PII_ALLOWLIST` inside email/phone scrubbing so official support contacts remain intact while arbitrary emails/phones (including `test@example.com` and `555-123-4567`) are masked.
- **Before-LLM Scrubbing:**
  - **`app/routers/chat.py`:** In `/chat` and `/chat/stream`, run `validate_query`, `input_guard`, and `check_llama_guard` on raw input first, then scrub `clean_query = redact_sensitive_data(request.query)` and string `content` values in `request.chat_history` before `prepare_chat_context`, `rag_agent`, `save_exchange`, and `ChatResponse.query`. Keep zero-delay `redact_sensitive_data(chunk.content)` on live SSE chunks and `redact_sensitive_data(streamed_text)` before final `save_exchange`.
  - **`app/services/chat_service.py`:** Scrub loaded `summary` / `user_profile` strings in `prepare_chat_context` before condensation or graph execution (catching any legacy memory).
  - **`app/engine/ingestion.py`:** Scrub loaded document `page_content` with `redact_sensitive_data` after malicious-instruction filtering so secrets in uploaded docs are never indexed into Qdrant.
  - **`app/engine/context_builder.py`:** Scrub `document.page_content` inside `build_context()` before assembling `{context}` so legacy already-indexed Qdrant chunks are also clean before reaching the LLM.
  - **`app/graph/workflow.py`:** Scrub Tavily `web_search` result `content` when building web `Document` objects (so neither `{context}` nor UI `sources` snippets contain scraped secrets/emails), scrub `history_str` before prompt formatting in `generate()`, and update `generate()` calls to `redact_sensitive_data(...)` without `use_presidio`.
- **Documentation (`README.md`, `docs/images/system_architecture.mmd`):**
  - Replace Microsoft Presidio mentions in Tier 3 descriptions with deterministic zero-RAM secret & structured-PII scrubbing (Before-LLM + Output scrubbing with Luhn validation and support-contact allowlist).
- **Tests (`tests/test_guardrails.py`):**
  - Keep existing PII redaction assertions passing and add tests for new secret patterns, Luhn validation vs. non-card numbers, allowlisted support contacts, Before-LLM scrubbing (`build_context`, `web_search`, `ingestion`), and input/history scrubbing in `/chat` & `/chat/stream`.

## Left to Implement
Upon approval of this updated design, create the step-by-step implementation plan and apply the edits above, then run `pytest` to verify all existing and new tests pass.
