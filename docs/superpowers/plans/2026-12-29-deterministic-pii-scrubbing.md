# Deterministic Secret & Structured PII Scrubbing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the un-installed Microsoft Presidio stub with a zero-RAM, deterministic credential and structured-PII scrubber applied before LLM/LangSmith/Qdrant calls and on outputs without delaying SSE streaming.

**Architecture:** Harden `redact_sensitive_data()` in `app/guardrails/output.py` using stdlib `re` patterns, Luhn checksum validation, and an explicit support-contact allowlist from `app/core/config.py`. Apply the scrubber at ingress (`/chat`, `/chat/stream`), context preparation (`prepare_chat_context`, `ingestion`, `build_context`, `web_search`, `generate`), and zero-buffer output/persistence paths, then align docs and test coverage.

**Tech Stack:** Python 3.10+/3.11, FastAPI, Pydantic Settings v2, LangChain Core, LangGraph, pytest.

**Spec:** `docs/superpowers/specs/2026-12-27-deterministic-pii-scrubbing-design.md`

## Global Constraints
- ~0 MB extra RAM overhead (Python stdlib `re` only; zero `presidio-*`, `spacy`, or external NER calls).
- Preserve `redact_sensitive_data(text: str) -> str` signature compatibility across callers and `tests/test_guardrails.py`.
- Zero added streaming TTFT holdback buffer on `/chat/stream` (Option A).
- Ignore stale `ENABLE_PRESIDIO` env vars safely via `Settings.Config.extra = "ignore"`.
- Modify only files listed in the approved spec (no unrelated guardrail, CORS, auth, or OOD changes).

## Review Focus
- Non-Luhn 13–16 digit IDs/timestamps (`12345678901234`) must NOT be redacted as `[REDACTED_CC]`, while Luhn-valid cards (`4111-1111-1111-1111`) ARE masked.
- Allowlisted official support contacts (`support@example.com`, `1-800-555-0199`) must stay unmasked across inputs, retrieved chunks, and outputs, while arbitrary emails/phones (`test@example.com`, `555-123-4567`) ARE masked.
- Uncredentialed service URLs (`redis://redis:6379/0`, `http://qdrant:6333`) must NOT be masked, while credentialed URLs (`postgres://admin:secret@db:5432/app`) ARE masked.
- Client-supplied `request.chat_history` content strings on `/chat` and `/chat/stream` must be scrubbed alongside `request.query` before `prepare_chat_context` and `rag_agent`.
- `ENABLE_PII_REDACTION = False` bypasses scrubbing cleanly, and `redact_sensitive_data("")` / `None` safely returns `""`.

---

### Task 1: Config & Zero-RAM Scrubber (`config.py` + `output.py`)

**Files:**
- Modify: `app/core/config.py:67-80`
- Modify: `app/guardrails/output.py:1-83`
- Test: `tests/test_guardrails.py`

**Interfaces:**
- Consumes: `settings.ENABLE_PII_REDACTION: bool`, `settings.PII_ALLOWLIST: list[str]` from `app/core/config.py`
- Produces: `redact_sensitive_data(text: str) -> str` in `app/guardrails/output.py`

- [ ] **Step 1: Write failing tests in `tests/test_guardrails.py`**

Add tests for expanded token types (`ghp_`, `github_pat_`, `tvly-`, `lsv2_`, `AIza`, `xoxb-`, raw JWT `eyJ...`, PEM private keys, `postgres://user:pass@`), uncredentialed `redis://redis:6379/0` preservation, Luhn-valid card masking vs. non-Luhn 14-digit ID preservation, `PII_ALLOWLIST` preservation (`support@example.com`, `1-800-555-0199`), `ENABLE_PII_REDACTION=False` bypass, and empty/None safety.

- [ ] **Step 2: Run tests to verify they fail**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_guardrails.py -v`
Expected: FAIL on new assertions (missing patterns, false-positive CC masking, allowlisted support contacts masked, `ENABLE_PII_REDACTION` missing).

- [ ] **Step 3: Update `app/core/config.py` and `app/guardrails/output.py`**

In `app/core/config.py`, replace `ENABLE_PRESIDIO: bool = True` with `ENABLE_PII_REDACTION: bool = True` and `PII_ALLOWLIST: list[str] = ["support@example.com", "1-800-555-0199"]`.
In `app/guardrails/output.py`:
- Remove `_presidio_analyzer`, `_presidio_anonymizer`, `_presidio_initialized`, `_get_presidio_engines()`, and `use_presidio` argument.
- Implement `_is_valid_luhn(digits: str) -> bool`, `_is_allowlisted_value(value: str, allowlist: set[str], allowlist_digits: set[str]) -> bool`, expanded `PII_SECRET_PATTERNS`, and ordered scrubbing in `redact_sensitive_data(text: str) -> str`.

- [ ] **Step 4: Run tests to verify Task 1 passes**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_guardrails.py -v`
Expected: PASS

---

### Task 2: Before-LLM Pipeline Scrubbing (`ingestion.py`, `context_builder.py`, `chat_service.py`, `workflow.py`, `chat.py`)

**Files:**
- Modify: `app/engine/ingestion.py:44-56`
- Modify: `app/engine/context_builder.py:1-20`
- Modify: `app/services/chat_service.py:30-55`
- Modify: `app/graph/workflow.py:184-260,335-355`
- Modify: `app/routers/chat.py:30-115,152-285`
- Test: `tests/test_guardrails.py`

**Interfaces:**
- Consumes: `redact_sensitive_data(text: str) -> str` from `app/guardrails/output.py`
- Produces: Scrubbed `clean_query`, `clean_history`, `summary`, ingested chunks, `build_context()`, and Tavily `web_search` documents across `/chat` and `/chat/stream` without streaming holdback delay.

- [ ] **Step 1: Write failing tests in `tests/test_guardrails.py`**

Add tests verifying:
1. `build_context()` masks credentials/emails while keeping allowlisted support contacts.
2. `web_search()` masks secrets/emails in returned Tavily `Document`s and `sources` snippets before generation.
3. `ingest_documents()` masks secrets/emails in loaded documents before `chunk_documents()` / `index_documents()`.
4. `prepare_chat_context()` masks legacy PII/secrets in retrieved `summary` and `user_profile`.
5. `/chat` and `/chat/stream` scrub `request.query` and `request.chat_history` before passing them to `prepare_chat_context` / `rag_agent` / `save_exchange` / `ChatResponse.query`, while raw `validate_query` still inspects the raw input first.

- [ ] **Step 2: Run tests to verify they fail**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_guardrails.py -v`
Expected: FAIL on Before-LLM assertions.

- [ ] **Step 3: Implement Before-LLM scrubbing and clean up `use_presidio` calls**

- `app/engine/ingestion.py`: scrub `document.page_content = redact_sensitive_data(document.page_content)` on loaded documents before `chunk_documents()`.
- `app/engine/context_builder.py`: scrub `document.page_content` inside `build_context()` before assembling context blocks.
- `app/services/chat_service.py`: scrub `summary` and `user_profile` strings inside `prepare_chat_context()`.
- `app/graph/workflow.py`: scrub Tavily `result.get("content", "")` inside `web_search()` before constructing `Document`; scrub `history_str` in `generate()`; call `redact_sensitive_data(...)` cleanly.
- `app/routers/chat.py`: in `/chat` and `/chat/stream`, run `validate_query`, `input_guard`, and `check_llama_guard` on raw `request.query` first, then scrub `clean_query` and `clean_history` before `prepare_chat_context`, `rag_agent`, `save_exchange`, and `ChatResponse.query`; replace `use_presidio=False` calls with `redact_sensitive_data(...)`.

- [ ] **Step 4: Run tests to verify Task 2 passes**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_guardrails.py tests/test_context_builder.py tests/test_ingestion.py tests/test_integration.py -v`
Expected: PASS

---

### Task 3: Documentation Alignment & Full Suite Verification

**Files:**
- Modify: `README.md:50,123,225,329`
- Modify: `docs/images/system_architecture.mmd:39`

- [ ] **Step 1: Update Tier 3 Presidio wording in `README.md` and `docs/images/system_architecture.mmd`**

Replace Microsoft Presidio references with deterministic zero-RAM Before-LLM & Output secret/structured-PII scrubbing (`ENABLE_PII_REDACTION`, Luhn check, support-contact allowlist).

- [ ] **Step 2: Verify no stale Presidio code/doc references remain**

Run: `git grep -niE "presidio|use_presidio"`
Expected: Only historical spec/plan files (or zero matches in `app/`, `tests/`, `README.md`, `docs/images/system_architecture.mmd`).

- [ ] **Step 3: Run complete pytest suite**

Run: `.\.venv\Scripts\python.exe -m pytest -v`
Expected: All tests pass with 0 failures.
