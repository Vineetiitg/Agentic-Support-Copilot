# Agentic Support Copilot

A full-stack RAG support assistant built with FastAPI, LangGraph, Qdrant, Redis, PostgreSQL, and React. It answers product documentation questions with sentence-level `[doc_id]` citations, streams responses over SSE, retracts ungrounded drafts during retries, and runs within a `1 GB` RAM (`t2.micro`) CPU budget.

[![Live Demo on AWS EC2](https://img.shields.io/badge/Live%20Demo-AWS%20EC2-orange?logo=amazon-aws)](https://supportcopilot.me/)
[![codecov](https://codecov.io/gh/Vineetiitg/Agentic-Support-Copilot/graph/badge.svg)](https://codecov.io/gh/Vineetiitg/Agentic-Support-Copilot)

## Demo and UI previews

<div align="center">
  <img src="./docs/images/demo.gif" alt="Support Copilot Live Demo" width="90%">
  <p><em>SSE token streaming, source expansion, and documentation-grounded answers.</em></p>
</div>

<br/>

<details open>
<summary><b>Interface screenshots (click to collapse / expand)</b></summary>
<br/>
<div align="center">
  <h3>Docs Chat and Expandable Citations</h3>
  <img src="./docs/images/chat_interface.png" alt="Support Docs Copilot Chat Workspace" width="85%">
  <p><em>Documentation reader layout with streamed Markdown answers, route/latency metadata, and expandable source snippets.</em></p>
  <br/>

  <h3>Out-of-Domain Refusals and Guardrails</h3>
  <img src="./docs/images/guardrail_and_retrieval.png" alt="Document Grounding and Guardrail Interception" width="85%">
  <p><em>Source-cited answers for in-domain queries and zero-citation refusals for out-of-domain prompts.</em></p>
  <br/>

  <h3>Role-Based Sign-In</h3>
  <img src="./docs/images/login_page.png" alt="Role-Based Authentication Login Page" width="85%">
  <p><em>JWT authentication for standard users and admin supervisors.</em></p>
</div>
</details>

### Available GUI views

The frontend (`frontend/`, built with React 19, Vite, Tailwind CSS v4, and Zustand) has three routes served through Nginx at `http://localhost` (`https://localhost` behind Caddy):

- **Docs Chat (`/`):** Document-style light reader with a collapsible mobile drawer, saved conversation threads, a `Web search` fallback toggle (Tavily), SSE streaming with live draft retraction on retries, inline route/groundedness/latency tags, expandable `[doc_id]` source cards, and thumbs-up/down feedback.
- **Sign In (`/login`):** JWT sign-in (`admin` and `user` demo accounts, plus backend `/auth/register` support).
- **Admin Console (`/admin`):** Role-protected four-tab workspace:
  - **Live Sessions:** Inspect active user threads, view rolling memory summaries, and send supervisor replies into a thread.
  - **Documents:** Upload files (`.md`, `.txt`, `.html`, `.pdf`, `.docx`), queue background Arq re-indexing, check chunk counts, delete individual docs, or reset the Qdrant index.
  - **Evaluation:** Trigger background RAGAS evaluation runs (`5`, `55`, or `196` benchmark questions) and view rendered Markdown metric tables.
  - **Usage:** View real traffic vs. synthetic `loadtest_*` counts, cache hit rate, cached vs. fresh `p50`/`p95` latencies, feedback percentage, and route breakdown (`GET /admin/usage`).

---

## Project structure

```text
app/
├── routers/          # API route handlers (chat, admin, auth, sessions)
├── services/         # Chat orchestration, feedback, and usage analytics
├── engine/           # Loaders, chunking, Qdrant hybrid search, FlashRank/Cohere, Redis cache, memory
├── graph/            # LangGraph Self-RAG workflow and LLM judge loop
├── guardrails/       # Input validation, injection/OOD checks, PII/secret redaction
├── auth/             # SQLAlchemy async ORM (PostgreSQL / SQLite fallback) and JWT auth
├── core/             # Pydantic config, HTTP/2 pooled LLM clients, Qdrant/Redis clients
└── observability/    # Prometheus /metrics, stage timing, and CLI usage report
datasets/             # 55-question core FAQ (golden_qa.csv) and 196-question benchmark (eval_benchmark.csv)
scripts/              # Corpus fetcher (GitLab Markdown docs) and benchmark generator
tests/                # Unit, integration, benchmark, and Postgres/Redis/Qdrant E2E tests
frontend/             # React 19 + Tailwind CSS v4 frontend
```

## Tech stack

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110-009688?logo=fastapi)
![LangGraph](https://img.shields.io/badge/LangGraph-Self--RAG-orange?logo=langchain)
![Qdrant](https://img.shields.io/badge/Qdrant-Vector%20DB-red?logo=qdrant)
![Redis](https://img.shields.io/badge/Redis-Session%20%26%20Cache-DC382D?logo=redis)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker)
![Guardrails](https://img.shields.io/badge/Guardrails%20AI-Security-green)
![RAGAS](https://img.shields.io/badge/RAGAS-Evaluation-purple)
![Cohere](https://img.shields.io/badge/Cohere-Reranking-6c47ff?logo=cohere)

---

## System architecture

<div align="center">
  <img src="./docs/images/system_architecture_mermaid.png" alt="Agentic Support Copilot Production System Architecture" width="95%">
  <p><em>Request flow across Caddy TLS, React/Nginx, FastAPI, Redis semantic cache, Qdrant hybrid search, PostgreSQL 16, LangGraph Self-RAG, and Arq workers. (<a href="./docs/images/system_architecture.mmd">Mermaid source</a>)</em></p>
</div>

---

## How it works

1. **Hybrid retrieval and FlashRank reranking:**
   Qdrant indexes dense (`BAAI/bge-small-en-v1.5`) and sparse (`Qdrant/bm25`) vectors together and merges query variants with Reciprocal Rank Fusion (`k=60`). By default, `grade_documents` reranks with local ONNX FlashRank (`ms-marco-TinyBERT-L-2-v2`, `RERANKER_PROVIDER=flashrank`) and filters at `MIN_RELEVANCE_SCORE = 0.20` (falling back to `0.02` only when web search is off so short/terse questions still get evaluated). Cohere (`rerank-english-v3.0`) is supported if `RERANKER_PROVIDER=cohere` or `auto` is set.

2. **Two-tier model routing and streaming retraction:**
   Primary answers and query helpers use `FAST_LLM_MODEL` / `LLM_MODEL` (for example `deepseek/deepseek-v4-flash`) over pooled HTTP/2 clients. When top similarity hits `>= 0.88` on a single-intent query (`langgraph_optimistic`), the graph skips `grade_documents` and streams tokens directly. `evaluate_answer` checks groundedness with `SLOW_LLM_MODEL` (falling back to lexical/NLI checks only if the judge times out or fails). If the judge flags an answer as ungrounded, `/chat/stream` emits `\n__COPILOT_RESET__` to clear the bad draft in the UI and retries up to 3 times with `SLOW_LLM_MODEL` before falling back to a refusal.

3. **Semantic cache without cross-topic bleed (`1 GB` RAM friendly):**
   On startup, FAQs from `datasets/golden_qa.csv` are pre-warmed into Redis. A lookup scans cached embeddings (`>= 0.88` cosine similarity) and runs a Tier B precision check to reject lookalike queries (like *"Error Code 500"* vs *"Error Code 404"*, or *"MP4 upload"* vs *"supported formats"*). Because loading PyTorch `BAAI/bge-reranker-base` exceeded `1 GB` RAM on `EC2 t2.micro`, `CACHE_VERIFIER_MODE` defaults to `"lightweight"` (zero-PyTorch token/entity mismatch gate); the Cross-Encoder verifier remains available behind `CACHE_VERIFIER_MODE="cross_encoder"`.

4. **Background workers and persistence:**
   Document loading, chunking (`750` chars, `100` overlap), Qdrant indexing, and RAGAS evaluation run in Redis-backed Arq workers (`app/worker.py`) so API workers stay unblocked. PostgreSQL 16 (`asyncpg`, with `sqlite+aiosqlite` fallback for local dev/tests) stores users, chat threads, messages, ratings, document metadata, and evaluation runs.

5. **Guardrails across input, context, and SSE streams:**
   - **Pre-retrieval checks:** Validates query length (`MAX_QUERY_LENGTH=2000`), enforces Redis per-minute rate limits (`RATE_LIMIT_PER_MINUTE=30`), checks literal prompt-injection patterns plus optional Llama Guard 3, and runs both regex OOD patterns and a zero-extra-RAM FastEmbed semantic OOD/jailbreak check (`BAAI/bge-small-en-v1.5`) to return static refusals quickly without calling an LLM.
   - **Ingestion and web search isolation:** `filter_malicious_documents()` scans uploaded files and live Tavily snippets for prompt-injection overrides, `build_context()` wraps chunks inside `<untrusted_document_data>` delimiters, and `strip_untrusted_markdown()` removes external Markdown image links.
   - **PII/secret scrubbing and buffered SSE streaming:** Deterministic regex scrubbers (API keys, JWTs, PEM private keys, credentialed DB/Redis URLs, Bearer tokens, passwords, Luhn-checked credit cards, SSNs, emails, and phones with `PII_ALLOWLIST` exemptions) scrub queries, history, memory summaries, and chunks before any LLM call. On `/chat/stream`, `StreamingOutputSanitizer` holds a short lookback tail across token boundaries so secrets split across chunks are masked before reaching the client. Refusals and uncited missing-doc replies automatically zero out `sources`.

6. **Observability and load testing:**
   The backend exposes Prometheus metrics at `GET /metrics` (blocked externally through `/api/metrics` in `frontend/nginx.conf`), tracks real vs. synthetic load-test traffic in `app/services/usage_service.py` and `python -m app.observability.usage_report`, and includes `benchmark.py` for concurrent HTTP and SSE Time-to-First-Token (`TTFT`) benchmarking.

---

## RAGAS evaluation and datasets

### Core 55-question FAQ (`datasets/golden_qa.csv`)

Measured via `app/tests/eval_rag.py` (`reports/eval_report.md`) across documentation lookups, compound questions, informal phrasing, and OOD refusals:

| Metric | Score | Notes |
| :--- | :---: | :--- |
| Faithfulness | **0.8977** | Groundedness checked against retrieved chunks |
| Context Recall | **0.9773** | Hybrid search + RRF multi-query retrieval |
| Answer Relevancy | **0.8042** | Direct answers matched to question intent |
| Answer Correctness | **0.8029** | Alignment with reference answers |
| Context Precision | **0.7386** | Reranker filtering noisy chunks |

- Questions evaluated: `55`
- Source hit rate: `100%` (`1.000`)
- Average end-to-end latency: `3,823.31 ms`
- OOD guardrail interceptions: `11 / 11` (`100.0%`)

### Expanded corpus and benchmark (`datasets/eval_benchmark.csv`)

To test beyond the 7 small sample files in `data/docs/`, the repository now includes **62 curated GitLab product Markdown docs** in `data/docs/gitlab/` (`scripts/build_gitlab_corpus.py`), bringing the indexed knowledge base to **69 documents / 1,305 chunks**, paired with a **196-question benchmark** (`datasets/eval_benchmark.csv`, generated with `scripts/generate_benchmark.py`):
- `167` in-domain queries (including `18` cross-document multi-hop pairs and slang/negation checks)
- `29` OOD queries (`15` caught by regex blocklists + `14` semantic tech OOD and missing-doc GitLab traps)

Run RAGAS against the expanded benchmark inside Docker:

```bash
docker exec -it $(docker compose ps -q backend) python -m app.tests.eval_rag --dataset datasets/eval_benchmark.csv
```

---

## Quick start (Docker Compose)

1. Clone and create your `.env` file:
   ```bash
   git clone https://github.com/Vineetiitg/Agentic-Support-Copilot.git
   cd Agentic-Support-Copilot
   cp .env.example .env
   ```

2. Set at least your OpenRouter/OpenAI-compatible key and model settings in `.env`:
   ```env
   PROJECT_NAME="Support Docs Copilot"
   OPENROUTER_API_KEY=your_api_key_here
   OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
   LLM_MODEL=deepseek/deepseek-v4-flash
   FAST_LLM_MODEL=deepseek/deepseek-v4-flash
   SLOW_LLM_MODEL=gpt-4o-mini

   COLLECTION_NAME=support_docs
   RETRIEVAL_MODE=hybrid
   RETRIEVAL_TOP_K=6

   RERANKER_PROVIDER=flashrank
   FLASHRANK_MODEL=ms-marco-TinyBERT-L-2-v2
   RERANKER_ENABLED=true
   RERANKER_TOP_N=5
   CACHE_VERIFIER_MODE=lightweight

   ENABLE_GUARDRAILS=true
   ENABLE_PII_REDACTION=true
   ```

3. Build and start Postgres, Qdrant, Redis, FastAPI, Arq worker, Frontend, and Caddy:
   ```bash
   docker compose up --build -d
   ```

4. Optional: re-ingest docs manually (auto-ingestion also runs on startup if the registry is empty):
   ```bash
   docker exec -it $(docker compose ps -q backend) python -m app.engine.ingestion ingest
   ```

5. Open the app:
   - **Frontend UI (Nginx / Caddy):** [http://localhost](http://localhost) or [https://localhost](https://localhost)
   - **FastAPI Swagger UI:** [http://localhost:8000/docs](http://localhost:8000/docs)
   - **Qdrant Dashboard:** [http://localhost:6333/dashboard](http://localhost:6333/dashboard)

<details>
<summary><b>Running locally without Docker</b></summary>

1. Start Qdrant (`docker run -p 6333:6333 qdrant/qdrant`) and Redis (`docker run -p 6379:6379 redis:7-alpine`), or set `QDRANT_LOCATION=./qdrant_data` for embedded disk mode.
2. Create a virtual environment and install backend dependencies:
   ```bash
   python -m venv .venv
   # Windows: .venv\Scripts\activate
   # Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Run ingestion and start FastAPI:
   ```bash
   python -m app.engine.ingestion ingest
   uvicorn app.main:app --reload --port 8000
   ```
4. Start the React dev server in a second terminal (`http://localhost:5173`):
   ```bash
   cd frontend
   npm ci
   npm run dev
   ```

</details>

---

## Testing, CI, and benchmarking

GitHub Actions (`.github/workflows/ci.yml`) runs three jobs on pushes and PRs:
- `test`: `ruff check app tests` and `python -m pytest -m "not e2e" --cov=app --cov-report=xml --cov-fail-under=55`
- `e2e-services`: `docker compose config -q` plus `RUN_E2E=1 python -m pytest -m e2e -v` against live PostgreSQL 16, Redis 7, and Qdrant containers
- `frontend`: `npm ci`, `npm run lint` (`oxlint`), and `npm run build` (`tsc -b && vite build`)

Run HTTP load and streaming TTFT benchmarks with `benchmark.py` (use a `loadtest_*` username on production so synthetic load stays separated from real user stats in `GET /admin/usage` and `python -m app.observability.usage_report`):

```bash
python benchmark.py --username loadtest_runner --password <password>
```

Common `Makefile` shortcuts:

```bash
make build       # Build Docker images
make up          # Start the Docker Compose stack
make ingest      # Ingest documents into Qdrant inside backend
make test        # Run pytest inside backend
make eval        # Run RAGAS evaluation
make benchmark   # Run benchmark.py
make logs        # Follow container logs
make down        # Stop containers
```

---

## Authentication and demo accounts

Protected endpoints require a Bearer JWT from `POST /auth/login` or `POST /auth/register`, persisted in PostgreSQL (`users` table) or SQLite locally. Seeded local accounts for testing are `admin / admin123` (Admin Console access) and `user / user123` (standard user), and the `/login` page pre-fills demo credentials for local testing. Feedback ratings go to `/chat/feedback` (`GET /admin/feedback`), and evaluation history is exposed at `GET /admin/eval/history`.
