# Agentic Support Copilot v2: Hybrid Multi-User Access Control, Per-User Gmail & HITL Tools Design

**Version:** v2.0  
**Date:** 2026-12-30  
**Status:** Finalized (Post Builder Check — Ready for Implementation Planning)  
**Target Stack:** Python 3.11, FastAPI, LangGraph, Qdrant, Redis, PostgreSQL 16 (`asyncpg` / `aiosqlite`), React 19 + Tailwind CSS v4  

---

## 1. Intent & Why

Currently (`v1`), Agentic Support Copilot authenticates users (`admin` and `user` roles in `app/auth/security.py`), isolates chat sessions by `user_id`, and executes read-only RAG (`Qdrant`) plus optional public web fallback (`Tavily`). However:
1. **No Knowledge or Cache Access Control:** `_search_single_query()` (`app/engine/retriever.py`) searches one global `support_docs` collection with zero permission filtering, `GET /documents` returns all docs to every authenticated user, and Redis `semantic_cache` serves cached entries across all users regardless of privilege.
2. **No Actionable Support / Workplace Tools:** The agent cannot inspect live user status (account tier, rate limits, leave balances, manager/HR contacts), search/draft/send Gmail, escalate tickets with thread context, or search/file GitHub issues.
3. **No Self-Signup or Integration Settings UI:** `POST /auth/register` exists on the backend but isn't exposed on `LoginPage.tsx`, and employees have no UI to connect per-user OAuth integrations or confirm high-risk write actions safely.

**v2 Goal:** Evolve the platform into a **Unified Hybrid Support & Employee Workspace** serving both **external customers** (product help, tier-scoped docs, support escalation, deduplicated GitHub bug filing) and **internal employees** (department-scoped handbook/engineering/HR docs, verified directory/leave lookups, per-user Gmail inbox triage & HR/IT email drafting with Human-in-the-Loop confirmation).

---

## 2. Goals, Non-Goals & Anti-Goals

### Goals
- **Unified Portal with Strict Identity Boundaries:** Single app supporting `customer` (`free` / `pro` / `enterprise`), `employee` (`engineering` / `hr` / `support` / `general`), `guest` (unauthenticated when enabled), and `admin`, enforcing **customer/free-only** public self-signup (`POST /auth/register`).
- **Fail-Closed Document RBAC + Cache Partitioning:** Enforce Qdrant `metadata.visibility` filtering at query time, filter `GET /documents`, scope Redis semantic cache entries by `acl_scope` + `visibilities`, and bypass caching completely on personal/tool turns.
- **4 Cohesive High-Signal Tools + Gated Latency:**
  1. **Per-User Gmail (`search_my_gmail`, `create_gmail_draft`, `send_gmail`)** — employees/admins only, direct `httpx` calls against Gmail REST v1, encrypted OAuth refresh tokens per user.
  2. **Scoped Lookup (`check_my_status`)** — read-only Postgres/Redis lookup returning the caller's plan/rate-limit tier (customer) or verified manager/HR contacts & leave balance (employee).
  3. **Support Escalation & Live Handoff (`escalate_support_request`)** — flags `ChatSessionRecord.needs_human = True` for `Admin -> Live Sessions` and dispatches/previews Support Relay email.
  4. **GitHub Issue Tool (`search_github_issues`, `create_github_issue`)** — duplicate search first, confirmed creation of bug/doc-gap issues.
- **Human-in-the-Loop (HITL) Persistence (`pending_actions`):** Never execute write side-effects autonomously. Persist pending drafts in PostgreSQL, stream `\n__COPILOT_ACTION__` cards into chat, allow Edit / Send / Save Draft / Cancel, and verify ownership (`action.user_id == current_user.user_id`) on execution.
- **Live Demo & Abuse Resilience:** Run live Gmail/GitHub/SMTP whenever configured + connected, automatically provide full **Sandbox Preview & Audit Log** mode when OAuth/keys are absent, and enforce strict per-user daily caps on external actions.
- **Zero Regression on Fast Path & `1 GB RAM t2.micro`:** Keep cached FAQ (`<50 ms`) and standard RAG turns off the tool-calling path, and avoid heavy ML/SDK dependencies (`httpx` + existing deps plus `cryptography>=42.0.0` [~4 MB wheel] for vetted `Fernet` token encryption). `[Builder Call: add cryptography>=42.0.0 instead of hand-rolled stdlib crypto]`

### Non-Goals
- Multi-tenant enterprise SaaS billing (`Stripe`), SCIM identity sync, or per-company isolated VPCs.
- Heavy Google client SDK bundles (`google-api-python-client`) or separate microservices.
- Unconfirmed autonomous sending of emails or filing of public GitHub issues.
- Full LangGraph `AsyncPostgresSaver` serialization across every graph node (explicitly avoided in favor of lightweight `pending_actions` rows).

### Anti-Goals
- Allowing self-registration (`/auth/register`) to assign `employee`, `hr`, `support`, or `admin` privileges.
- Storing plaintext OAuth tokens in PostgreSQL, Qdrant, logs, or API responses.
- Returning restricted `hr` / `engineering` / `support` snippets or cached answers to `customer` or unauthorized-department callers.
- Breaking existing unit tests (`pytest -m "not e2e"`) or invalidating `datasets/golden_qa.csv` (`55` rows) / `datasets/eval_benchmark.csv` (`196` rows).

---

## 3. Constraints
- **Memory & Host Budget:** Production target runs on `1 GB RAM EC2 t2.micro` alongside Postgres, Redis, Qdrant, FastAPI, Arq worker, Frontend Nginx, and Caddy. New dependencies must remain minimal; Gmail & GitHub integrations use `httpx` (already pinned at `0.27.2`).
- **Database Compatibility:** Must work identically across PostgreSQL 16 (`asyncpg`) in Docker/CI and SQLite (`aiosqlite`) in local dev/unit tests, including idempotent schema upgrades on existing DB files/volumes during `init_db()`.
- **Backward Compatibility:**
  - `UserContext(role="...", user_id="...")` calls in existing tests must continue to construct cleanly with defaults (`user_type`, `tier`, `department`).
  - Existing demo logins (`admin / admin123`, `user / user123`) continue to work.
  - Unauthenticated `guest` mode (when `AUTH_ENABLED=True` via `resolve_user_optional`) sees `public` docs only: REST endpoints (`/integrations/*`, `/chat/actions/*`, `/admin/*`) enforce HTTP `401`/`403`, while unauthorized tool prompts inside `/chat` and `/chat/stream` return a polite HTTP `200` in-chat refusal (`route="guardrail_refusal"`, logging `tool_audit_logs(status="denied")`) so `useChat.ts` does not trigger jarring `/login` redirects on guests, and conversational support phrasing like `"need to talk to a human ASAP"` continues routing to `contact_info.html` RAG for `golden_qa.csv`. `[Builder Call]`
  - Existing `data/docs/api_docs.md` remains untouched so `datasets/golden_qa.csv` stays valid; tier-specific chat limits are documented in the UI (`check_my_status`) and v2 internal docs.

---

## 4. Approaches Considered & Decisions Made

| Decision Area | Alternatives Considered | Chosen Approach (`v2`) | Why |
| :--- | :--- | :--- | :--- |
| **Portal Topology** | 1. Unified role/dept portal; 2. Separate `/support` & `/workspace` SPAs; 3. Multi-org tenant SaaS | **Unified role/dept portal** with strict customer-only self-signup | Cleanest demo of cross-role RBAC in one codebase without maintaining two UIs or empty org boilerplate. |
| **Vector Isolation** | 1. Single collection + Qdrant `metadata.visibility` filter; 2. Separate Qdrant collections per role/dept | **Single Qdrant collection + payload `models.Filter`** | Zero duplicate RAM overhead on `t2.micro`, simple atomic cross-scope queries (`public` + `engineering`), O(1) index management. |
| **Gmail Integration** | 1. Per-user Google OAuth2 (employees) + Support Relay (customers) + Sandbox Preview fallback; 2. Mandatory live Google OAuth; 3. Single shared app Gmail only | **Per-user Google OAuth2 + Support Relay + Sandbox Preview fallback** | Employees read/draft from *their own* Gmail safely; customers don't need Google login to escalate; live demo visitors without OAuth still test real HITL flows safely. |
| **HITL Pause/Resume** | 1. Postgres `pending_actions` + `\n__COPILOT_ACTION__` SSE payload; 2. Full LangGraph `AsyncPostgresSaver` `interrupt()` | **`pending_actions` table + `\n__COPILOT_ACTION__`** | Zero checkpoint blob bloat in Postgres, resilient across page reloads, cleanly testable via REST endpoints (`confirm`/`cancel`). |
| **Tool Routing** | 1. Hybrid gated tool router (tool planner only on tool intent); 2. Full ReAct loop on every message | **Hybrid gated tool router** | Preserves `<50 ms` cached FAQ fast-path and keeps standard RAG latency untouched. |
| **Semantic Cache** | 1. Partition cache by `acl_scope` + `visibilities` & bypass on tool/personal turns; 2. Disable cache for restricted users | **Partitioned cache + bypass on personal/tool turns** | Keeps cache speedup safe for shared `public` / `engineering` doc FAQs while blocking all cross-role & personal data leaks. |

---

## 5. Architecture & Detailed Design

### 5.1 Identity, Roles & Database Schema (`app/auth/models.py`, `app/auth/database.py`, `app/auth/security.py`)

#### Extended User Context & JWT Claims
`UserContext` keeps `role` (`"admin" | "user" | "guest"`) and `user_id`, adding backward-compatible defaults:
- `user_type: str = "customer"` (`"customer" | "employee" | "admin" | "guest"`)
- `tier: str = "free"` (`"free" | "pro" | "enterprise"`)
- `department: str = "general"` (`"engineering" | "hr" | "support" | "general" | "public"`)

Backward-compatibility & immediate access revocation rules:
- If `role == "admin"` (e.g., unit tests or `AUTH_ENABLED=False`), helper `resolve_effective_scope(user)` treats user as admin with full access (`user_type="admin"`).
- `POST /auth/login` and `POST /auth/register` embed `sub`, `role`, `user_type`, `tier`, `department` in JWT claims and return them in `Token` / `/auth/me`.
- `POST /auth/register` strictly pins `role="user"`, `user_type="customer"`, `tier="free"`, `department="public"` regardless of client payload.
- **Immediate Revocation / Access Updates:** `resolve_user()` and `resolve_user_optional()` refresh current `(role, user_type, tier, department, is_active)` from Redis cache (`user_ctx:{username}`, TTL `60s`, invalidated immediately on `PATCH /admin/users/{username}/access`) backed by `UserRecord` in PostgreSQL/SQLite. If `is_active` is `False`, reject immediately with `401`/`403`. **Synthetic test fallback:** if `username` is absent from `UserRecord` (e.g. unit tests minting JWTs for `"testuser"` or `"alice"` without DB seeding), fall back safely to the signed JWT claims rather than breaking stateless unit tests. On frontend `403`, `/auth/me` re-syncs stale client role state cleanly.

#### Database Schema Additions (`app/auth/database.py`)
1. **`users` (`UserRecord`) additions:**
   - `user_type` (`String(32)`, default `"customer"`)
   - `tier` (`String(32)`, default `"free"`)
   - `department` (`String(64)`, default `"public"`)
   - `manager_email` (`String(255)`, nullable)
   - `hr_email` (`String(255)`, nullable, default `"hr@company.example"`)
   - `leave_days_remaining` (`Integer`, default `12`)
2. **`documents` (`DocumentRecordDB`) & `DocumentRecord` (`document_registry.json`) additions:**
   - `visibility` (`String(64)`, default `"public"`, index=True)
   - `owner_id` (`String(100)`, nullable, default `None`)
3. **`chat_sessions` (`ChatSessionRecord`) additions:**
   - `needs_human` (`Boolean`, default `False`, index=True)
   - `escalation_note` (`Text`, nullable)
4. **`user_integrations` (`UserIntegrationRecord`):**
   - `id`, `user_id` (`unique`, `index=True`), `provider` (`"google_gmail"`), `account_email`, `encrypted_access_token` (`Text`), `encrypted_refresh_token` (`Text`), `expires_at` (`DateTime`), `scopes` (`String(512)`), `created_at`, `updated_at`.
5. **`pending_actions` (`PendingActionRecord`):**
   - `id` (`String(64)`, UUID primary key), `user_id` (`index=True`), `session_id` (`index=True`), `tool_name` (`String(64)`), `title` (`String(255)`), `payload_json` (`JSON`), `status` (`"pending" | "executed" | "drafted" | "cancelled" | "failed"`), `sandbox_mode` (`Boolean`, default `False`), `result_json` (`JSON`, nullable), `created_at`, `resolved_at` (`DateTime`, nullable).
6. **`tool_audit_logs` (`ToolAuditLogRecord`):**
   - `id` (auto PK), `user_id` (`index=True`), `user_type`, `department`, `tool_name`, `action_kind` (`"read" | "write"`), `status` (`"success" | "sandbox_preview" | "denied" | "rate_limited" | "failed"`), `summary` (`Text`), `metadata_json` (`JSON`), `created_at` (`index=True`).

**Idempotent Startup Migration:** Inside `init_db()`, run safe dialect-aware `PRAGMA table_info(...)` (SQLite) / `information_schema.columns` checks (Postgres) and issue `ALTER TABLE ... ADD COLUMN` before seeding/querying so existing volumes upgrade cleanly without dropping data.

**Seeded Demo Users (`seed_default_users`):**
- Existing `admin / admin123` (`role="admin"`, `user_type="admin"`, `department="engineering"`)
- Existing `user / user123` (`role="user"`, `user_type="customer"`, `tier="free"`, `department="public"`)
- New showcase accounts (marked demo-only in `authStore` / `LoginPage`):
  - `alice_pro / demo123` (`role="user"`, `user_type="customer"`, `tier="pro"`, `department="public"`)
  - `rohan_eng / demo123` (`role="user"`, `user_type="employee"`, `tier="internal"`, `department="engineering"`, `manager_email="anita.lead@company.example"`, `hr_email="hr@company.example"`, `leave_days_remaining=14`)
  - `priya_hr / demo123` (`role="user"`, `user_type="employee"`, `tier="internal"`, `department="hr"`, `manager_email="vp.people@company.example"`, `hr_email="hr@company.example"`, `leave_days_remaining=18`)
  - `sam_support / demo123` (`role="user"`, `user_type="employee"`, `tier="internal"`, `department="support"`, `manager_email="support.lead@company.example"`, `hr_email="hr@company.example"`, `leave_days_remaining=10`)

---

### 5.2 Access Control Policy Module (`app/auth/permissions.py`)

Centralize all ACL rules in one dedicated module rather than duplicating role checks across routers, retriever, and cache:
- **`get_allowed_visibilities(user: UserContext) -> list[str]`:**
  - `admin`: `["public", "customer_pro", "internal", "engineering", "hr", "support", f"private:{user.user_id}"]` (plus wildcard admin bypass in `GET /documents` to manage all private docs if needed, or admin manages org docs).
  - `guest` / `customer(free)`: `["public"]` (+ `private:{user_id}` if authenticated).
  - `customer(pro | enterprise)`: `["public", "customer_pro", f"private:{user_id}"]`.
  - `employee(engineering)`: `["public", "customer_pro", "internal", "engineering", f"private:{user_id}"]`.
  - `employee(hr)`: `["public", "customer_pro", "internal", "hr", f"private:{user_id}"]`.
  - `employee(support)`: `["public", "customer_pro", "internal", "support", "engineering", f"private:{user_id}"]` *(support staff need engineering troubleshooting docs too)*.
  - `employee(general)`: `["public", "customer_pro", "internal", f"private:{user_id}"]`.
- **`get_allowed_tools(user: UserContext) -> set[str]`:**
  - `guest`: `set()` (no personal/write tools).
  - `customer`: `{"check_my_status", "escalate_support_request", "search_github_issues", "create_github_issue"}`.
  - `employee`: `{"check_my_status", "search_my_gmail", "create_gmail_draft", "send_gmail", "escalate_support_request", "search_github_issues", "create_github_issue"}`.
  - `admin`: all tools.
- **`get_acl_scope_key(user: UserContext) -> str`:** Deterministic string (`"admin"`, `"guest"`, `f"customer:{tier}"`, `f"employee:{department}"`) used to partition Redis semantic cache entries.

---

### 5.3 Knowledge Base Partitioning, Ingestion & Hybrid Filtering

#### Corpus Organization & New Internal Docs
- Keep existing 7 sample docs + general GitLab user docs tagged `public` (and enterprise/SSO/SCIM/audit docs as `customer_pro` or keep existing `eval_benchmark.csv` compatible — note: **CRITICAL RULE:** `eval_rag.py` and `eval_benchmark.csv` must continue to hit all 69 existing docs when run cleanly as admin/eval, while customer vs engineering isolation is verified clearly!). Specifically:
  - Keep core 7 docs + customer-facing GitLab docs (`personal_access_tokens`, `two_factor_auth`, `free_user_limit`, `free_push_limit`, `saml_sso`, `scim_setup`, `webhooks`, `merge_requests`, etc.) as `public` / `customer_pro`.
  - Tag deep GitLab CI/Admin/Container/CodeOwners/Runners/Audit docs (`gitlab_ci_*`, `gitlab_runners_scope.md`, `gitlab_container_registry_*`, `gitlab_audit_*`, `gitlab_custom_roles.md`, `gitlab_group_ssh_certificates.md`) under `data/docs/engineering/` (or `visibility="engineering"` via sidecar manifest `data/doc_visibility.json` — wait: using a clean `data/doc_visibility.json` mapping filename/prefix -> `visibility` keeps all existing paths in `data/docs/gitlab/` intact without breaking any file references!).
  - Add **7 new crisp company internal Markdown docs** in `data/docs/internal/`:
    - `company_leave_policy.md` (`internal`) — annual, sick (`<=3` days manager+HR notice, `>3` days medical note), casual leave rules.
    - `company_expense_reimbursement.md` (`internal`) — travel, home-office, approval limits.
    - `it_onboarding_access_sop.md` (`internal`) — requesting GitLab repo Maintainer access, VPN, MFA reset.
    - `hr_compensation_guidelines.md` (`hr`) — confidential L3–L6 pay bands, review cycle rules.
    - `hr_termination_and_pip_sop.md` (`hr`) — confidential HR escalation procedure.
    - `support_escalation_runbook.md` (`support`) — internal SLA triage, Tier 1 -> Engineering escalation criteria.
    - `eng_incident_oncall_runbook.md` (`engineering`) — Redis/Qdrant/PostgreSQL incident response playbook.
- **Ingestion & Registry Fixes (`app/engine/ingestion.py`, `app/engine/chunking.py`):**
  - Read `visibility` + `owner_id` from sidecar `data/doc_visibility.json` (plus optional upload form `visibility`), fallback to folder prefix (`data/docs/internal/...`, etc.) or `"public"`.
  - Attach `metadata["visibility"]` and `metadata["owner_id"]` to every chunk before indexing into Qdrant, and create a Qdrant keyword payload index on `metadata.visibility`.
  - Fix `delete_indexed_document(doc_id)` in `app/engine/ingestion.py` to unlink `Path(record["source_path"])` instead of `Path("data/docs") / source` so files in subdirectories are deleted properly.

#### Qdrant Query-Time Filter (`app/engine/retriever.py`)
- Add `allowed_visibilities: list[str] | None = None` to `retrieve_documents()`, `_search_single_query()`, and `_fetch_mentioned_source_docs_sync()`.
- When `allowed_visibilities is not None`:
  - Pass `filter=models.Filter(must=[models.FieldCondition(key="metadata.visibility", match=models.MatchAny(any=allowed_visibilities))])` directly to Qdrant vector/hybrid search (`asimilarity_search_with_score(..., filter=qdrant_filter)`) AND to `client.scroll()` in `_fetch_mentioned_source_docs_sync()`.
  - Also pre-filter `mentioned_sources` using `record.get("visibility", "public") in allowed_visibilities` so a customer typing `"hr_compensation_guidelines.md"` by filename receives zero chunks.

#### Redis Semantic Cache Scoping (`app/engine/semantic_cache.py`, `app/services/chat_service.py`)
- Namespace `_cache_key(query, acl_scope=acl_scope)` and store `"visibilities": sorted(doc_visibilities)` on cached records.
- `get_cached_answer(query, allowed_visibilities=...)` filters scanned cache entries so `set(entry.get("visibilities", ["public"])).issubset(allowed_visibilities)` MUST hold before returning a hit.
- Any request handled by tools (Gmail, account/leave lookup, escalation, GitHub issues) sets `skip_cache=True` (`no_cache`) — never read from or written to Redis semantic cache.

#### Semantic OOD Router Update (`app/engine/query_transform.py`)
- Add `"search gmail emails unread inbox leave request sick leave hr manager status quota github issue escalate human support"` to `_CORE_DOMAIN_PROTOTYPES` (while keeping `hr_compensation` / `leave` docs indexed under `data/docs/` anyway — note `_build_in_domain_texts()` only builds fast-path routing prototypes from `DATA_DIR` filenames/headers, which must NOT return sensitive chunk text to users; sanitize or use concise topic headers).

---

### 5.4 Gated Agent Tool Architecture, Tools & HITL Flow

#### Token Encryption & Secret/PII Scrubbing Split (`app/core/crypto.py`, `app/guardrails/output.py`)
- **OAuth Token Encryption:** Encrypt/decrypt per-user OAuth tokens at rest using `Fernet` (`cryptography>=42.0.0`, added to `requirements.txt`) with a URL-safe base64 SHA-256 key derived from `settings.OAUTH_ENCRYPTION_KEY or settings.SECRET_KEY`.
- **Two-Mode Scrubbing (`redact_secrets_only` vs. `redact_sensitive_data`):**
  - Extract `redact_secrets_only(text: str) -> str` for credentials and high-risk secrets (`PEM` keys, credentialed DB/Redis URLs, `Bearer` tokens, raw `JWT`s, API keys `sk-`/`ghp_`/`tvly-`/`lsv2_`/`AIza`/`xox*`, password literals, Luhn-validated credit cards, and SSNs).
  - Keep `redact_sensitive_data(text: str) -> str` applying **Secrets + Emails + Phones** (`PII_ALLOWLIST` respected) across RAG-only / guest / customer inputs, ingested docs, context chunks, SSE stream chunks, LLM-judge payloads, and **always** on stored `tool_audit_logs` summaries.
  - On authenticated `employee` / `admin` turns running Gmail or directory/account tools:
    - Input query/history & tool execution summaries scrub secrets via `redact_secrets_only()` (preserving `to`, `cc`, `manager_email`, `hr_email`, and sender emails in Gmail/directory lookups cleanly).
    - `StreamingOutputSanitizer` accepts `preserve_emails: bool = False` (set `True` on authenticated employee tool turns so returned manager/HR/Gmail addresses render cleanly while `sk-`/JWT/PEM/SSN/CC secrets remain masked token-across-token).
    - Outbound `send_gmail` / `create_gmail_draft` / `escalate_support_request` / `create_github_issue` payloads run `redact_secrets_only()` before execution, while `tool_audit_logs` records run full `redact_sensitive_data()` masking.

#### Per-User Tiered Rate Limiting (`app/guardrails/input.py`, `app/routers/chat.py`)
- Key `/chat` and `/chat/stream` rate limiting on `user:{user.user_id}` for authenticated callers and `ip:{client_host}` for `guest` users (behind proxy, `X-Forwarded-For` leftmost IP fallback when trusting proxy or `client.host` when direct).
- Tier limits (`RATE_LIMIT_BY_TIER` in `Settings`): `guest=20`, `free=20`, `pro=60`, `enterprise=120`, `employee=120`, `admin=300` requests/minute (honoring `RATE_LIMIT_PER_MINUTE=0` disablement for load benchmarks when overridden).

#### The 4 Cohesive Tool Modules (`app/tools/`)
1. **`app/tools/account_tools.py` — `check_my_status(user)`:**
   - Queries `UserRecord` + live Redis rate-limit key (`rate_limit:user:{user.user_id}`) + daily action counter strictly for `user.user_id`.
   - For `customer`: returns `{user_id, user_type, tier, rate_limit_per_minute, remaining_requests_this_minute, daily_actions_used, daily_actions_limit}`.
   - For `employee` / `admin`: returns `{user_id, user_type, department, manager_email, hr_email, leave_days_remaining, rate_limit_per_minute, remaining_requests_this_minute, gmail_connected, daily_actions_used, daily_actions_limit}`.
2. **`app/tools/gmail_tools.py` — `search_my_gmail`, `prepare_gmail_action`, `execute_gmail_action`:**
   - Requires `user_type in {"employee", "admin"}` (denied in chat with `200` polite message + `tool_audit_logs(status="denied")`, or `403` on REST APIs).
   - Uses Google OAuth2 (`https://accounts.google.com/o/oauth2/v2/auth`, scope `gmail.readonly` + `gmail.compose` + `gmail.send` + `userinfo.email`) and Gmail REST v1 via `httpx.AsyncClient` (auto-refreshing expired access tokens using encrypted `refresh_token`).
   - **Per-User Sandbox Fallback:** Unless `GMAIL_STRICT_LIVE: bool = False` is set to `True`, **any** employee without a connected `user_integrations` Gmail row (even when `GOOGLE_CLIENT_ID`/`SECRET` are configured on the server) cleanly falls back per-user to Sandbox Preview (`sandbox: true` labeled clearly in results/UI: simulated sample inbox messages on `search_my_gmail`, and formatted preview + `tool_audit_logs(status="sandbox_preview")` on draft/send) so demo/seeded accounts remain testable on live deployments without risking real external emails. When connected via OAuth, calls live Gmail REST v1 APIs.
3. **`app/tools/support_tools.py` — `prepare_support_escalation`, `execute_support_escalation`:**
   - Allowed for authenticated `customer`, `employee`, and `admin`.
   - On confirmation: marks `ChatSessionRecord.needs_human = True` + sets `escalation_note` so it surfaces immediately in `Admin -> Live Sessions`, sends email via configured Support Relay (SMTP/Gmail relay if `SMTP_HOST` or `SUPPORT_RELAY_*` configured, else Sandbox Preview log), and records `tool_audit_logs`.
4. **`app/tools/github_tools.py` — `search_github_issues`, `prepare_github_issue`, `execute_github_issue`:**
   - Uses `httpx.AsyncClient` against GitHub REST API (`GITHUB_REPO`, `GITHUB_TOKEN`).
   - Search runs read-only against `https://api.github.com/search/issues` (or sandbox sample if `GITHUB_REPO` unset); issue creation requires HITL confirmation and falls back cleanly to Sandbox Preview when `GITHUB_TOKEN` is absent.

#### Daily Rate Limit & Guardrail Enforcement (`app/tools/executor.py`)
- Before executing any external write action (`send_gmail`, `create_gmail_draft`, `escalate_support_request`, `create_github_issue`):
  1. Re-verify `tool_name in get_allowed_tools(user)` (`403` on REST APIs, `200` polite denial in `/chat`).
  2. Count today's executed external write actions in `tool_audit_logs` for `user.user_id`; reject with `429` if `>= DAILY_EXTERNAL_ACTION_LIMIT` (`5` default for free customers, higher configurable cap for employees/pro).
  3. Apply `redact_secrets_only()` on outbound payload before dispatch and write `redact_sensitive_data()` sanitized summary to `tool_audit_logs`.

#### LangGraph Flow with Gated Tool Routing (`app/graph/workflow.py`)
1. `tool_intent_gate(state)` (runs lightweight cue check across all requests; pure FAQ docs queries bypass immediately with zero extra LLM call; explicit `"need to talk to a human"` keeps matching `contact_info.html` RAG unless escalation/email/ticket is requested):
   - If the caller's role is unauthorized for the matched tool (`guest` or `customer` asking for Gmail), route cleanly to an in-chat permission denial response (`route="guardrail_refusal"`) and log `tool_audit_logs(status="denied")` with zero external/DB writes.
   - Otherwise, uses `FAST_LLM_MODEL` structured output / tool-selection prompt restricted dynamically to `get_allowed_tools(user)` to pick read tools (`check_my_status`, `search_my_gmail`, `search_github_issues`) and/or a write-action draft (`send_gmail`, `create_gmail_draft`, `escalate_support_request`, `create_github_issue`), plus whether RAG docs are also needed (`needs_rag: bool`).
2. `run_tools` node:
   - Executes read tools cleanly, injects results into `<untrusted_tool_data>` (running `document_has_malicious_instruction()` on external email/GitHub snippets so poisoned emails or issue bodies cannot prompt-inject the copilot!).
   - If a write tool was requested, builds the structured payload (pre-filling verified manager/HR emails from Postgres for leave requests!) and sets `pending_action_draft` in `GraphState`.
3. `retrieve` -> `grade_documents` -> `generate` -> `evaluate_answer`:
   - `retrieve` runs when `needs_rag` is true (using `allowed_visibilities` filter!).
   - `generate` synthesizes the final response from retrieved docs + `<untrusted_tool_data>`, while passing tool context to `evaluate_answer` so groundedness judging validates both `[doc_id: ...]` and `[tool: ...]` claims.
4. Router post-processing (`app/routers/chat.py`):
   - If `pending_action_draft` is present, insert `PendingActionRecord` in Postgres and return it on `ChatResponse.pending_action` (JSON) or emit `\n__COPILOT_ACTION__<json>` in `/chat/stream` before `\n__COPILOT_META__`.

---

### 5.5 API Endpoints (`app/routers/integrations.py`, `actions.py`, `admin.py`, `auth.py`)
- **`GET /integrations/status` & `GET /integrations/google/login` & `GET /integrations/google/callback` & `DELETE /integrations/google`:** Per-user OAuth connection lifecycle (`employee`/`admin` for Gmail; returns `{configured, connected, account_email, sandbox_mode}` cleanly).
- **`POST /chat/actions/{action_id}/confirm` & `POST /chat/actions/{action_id}/cancel`:** Executes (with optional edited `payload` overrides for `to`/`subject`/`body`/`title`) or cancels a `PendingActionRecord`, verifying `record.user_id == user.user_id` and checking tool RBAC + daily action cap + writing `tool_audit_logs`.
- **`GET /admin/users` & `PATCH /admin/users/{username}/access`:** Admin-only endpoints to list users and update `user_type`, `tier`, `department`, `manager_email`, `hr_email`, `leave_days_remaining`, `is_active`.
- **`GET /admin/audit` & `GET /integrations/audit`:** Admin views org-wide `tool_audit_logs`; authenticated users view only their own recent tool history.
- **`POST /admin/upload` & `PATCH /admin/documents/{doc_id}/visibility`:** Support setting document `visibility` (`public`, `customer_pro`, `internal`, `engineering`, `hr`, `support`).

---

### 5.6 Frontend Updates (`frontend/src/`) — Preserving Clean Light Documentation Desk
- **`LoginPage.tsx`:** Clean **Sign in / Sign up** mode tabs (`POST /auth/register` creates customer free account) + compact collapsible/clean **Quick demo accounts** selector (`Customer Free`, `Customer Pro`, `Engineering`, `HR`, `Support`, `Admin`).
- **`ChatMessage.tsx` & `useChat.ts`:** Parse `\n__COPILOT_ACTION__` markers, render a restrained inline **Pending Action Card** (editable recipient/subject/body, `Approve & Send`, `Save as Draft` when Gmail, `Cancel`, and settled status badge after resolution without neon glow).
- **New `SettingsPage.tsx` (`/settings`, linked from sidebar footer/nav):** Displays current `role / user_type / department / tier`, accessible document visibility pills, **Gmail Connection** panel (`Connect Google Gmail` / `Connected as ...` / `Sandbox preview mode active`), and personal action audit table.
- **`AdminPage.tsx`:**
  - **Documents tab:** Visibility selector on Upload + `Visibility` badge column on table.
  - **Live Sessions tab:** Highlight `needs_human` sessions at top with clean amber `"Needs human"` badge.
  - **New Access & Audit tab (or sub-views):** User table with inline role/department/tier assignment (`PATCH /admin/users/...`) and `Tool Audit Log` table.

---

## 6. Left to the Builder
- Exact wording and sample policies inside the 7 new Markdown files (`data/docs/internal/*`).
- Exact `tool_intent_gate` heuristic keywords + structured Pydantic tool-call prompt tuning.
- OAuth state CSRF nonce signing using `settings.SECRET_KEY` (HMAC/JWT short-lived state parameter passed across Google redirect).
- Exact daily cap defaults and strict toggle names in `Settings` (`DAILY_EXTERNAL_ACTION_LIMIT: int = 5`, `GMAIL_STRICT_LIVE: bool = False`, `RATE_LIMIT_BY_TIER`, `GOOGLE_OAUTH_SCOPES`, etc.) and comprehensive unit/integration/E2E test fixtures (`tests/test_rbac_and_tools.py`).
