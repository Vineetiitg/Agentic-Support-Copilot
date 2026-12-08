# Agentic Support Copilot

> **An Enterprise-Grade, Self-Correcting RAG System with Semantic Caching & Cross-Encoder Reranking**

[![Live Demo on AWS EC2](https://img.shields.io/badge/Live%20Demo-AWS%20EC2-orange?logo=amazon-aws)](https://supportcopilot.me/)
[![codecov](https://codecov.io/gh/Vineetiitg/Agentic-Support-Copilot/graph/badge.svg)](https://codecov.io/gh/Vineetiitg/Agentic-Support-Copilot)

**Agentic Support Copilot** is a high-precision technical support assistant engineered to resolve product documentation queries with verified per-sentence `[doc_id]` source citations and self-correcting groundedness guardrails.

Built with **LangGraph reflection loops**, **Qdrant hybrid retrieval**, **Cohere & FlashRank cross-encoder reranking**, and a **dual-tier Redis semantic cache with bidirectional Cross-Encoder verification**, the copilot delivers sub-second responses for cached inquiries and offloads heavy background ingestion and evaluation tasks to **distributed Arq workers**.

## 🎬 Demo & Previews

<div align="center">
  <img src="./docs/images/demo.gif" alt="Support Copilot Live Demo" width="90%">
  <p><em>✨ Live Action: Real-time token streaming, speculative model routing, and automatic document citations in action.</em></p>
</div>

<br/>

<details open>
<summary><b>📸 Detailed Interface Screenshots (Click to collapse / expand)</b></summary>
<br/>
<div align="center">
  <h3>💬 Core Chat Experience & Confidence Scoring</h3>
  <img src="./docs/images/chat_interface.png" alt="Support Docs Copilot Core Experience" width="85%">
  <p><em>Real-time streaming technical support with confidence scoring and multi-turn dialogue memory.</em></p>
  <br/>

  <h3>🛡️ Grounded Document Retrieval & Guardrail Interception</h3>
  <img src="./docs/images/guardrail_and_retrieval.png" alt="Document Grounding and Guardrail Interception" width="85%">
  <p><em>Verified document citations with instant out-of-domain refusal (intercepts non-technical questions without hallucinating).</em></p>
  <br/>

  <h3>🔐 Secure Authentication & Role-Based Access Control</h3>
  <img src="./docs/images/login_page.png" alt="Role-Based Authentication Login Page" width="85%">
  <p><em>Modern dark-mode UI with role-based JWT authentication for standard users and administrative supervisors.</em></p>
</div>
</details>

## 🌟 Key Features

- 🧠 **Speculative Retrieval:** Dynamically routes requests across specialized cutting-edge models!
- ⚡ **Dual-Tier Semantic Caching:** Sub-second cached responses combining Redis cosine scan (`>= 0.88`) with a bidirectional **Cross-Encoder Precision Gate (`BAAI/bge-reranker-base`, `>= 0.75`)** to prevent semantic cache bleed!
- 🛡️ **JWT Auth & PostgreSQL Persistence:** Async SQLAlchemy 2.0 (`asyncpg` / `aiosqlite` fallback) storing users (`/auth/register`), permanent chat sessions, thumbs-up/down feedback, document metadata, and RAGAS eval history, with 1-click Demo Admin login in the UI.
- 📊 **Visible Engineering Telemetry:** Chat responses surface live route badges (`Semantic Cache Tier B`, `LangGraph Optimistic`, `Judge Verified`, `Guardrail Refusal`), Cross-Encoder scores, confidence, latency, and expandable `[doc_id]` source citations.
- 🦸 **Hallucination Redaction & Self-Correction:** Self-RAG agent detects hallucinations, retries up to 3x in background, and immediately redacts ungrounded answers!
- 🎯 **Hybrid Reranking:** Dense + Sparse embeddings supercharged by Cohere/FlashRank with 0.02 noise cutoff.
- 🚀 **Async Background Workers:** Heavy ingestion tasks effortlessly offloaded to Redis Arq.
- 🛑 **3-Tier Guardrails:** Llama Guard 3, Cross-Encoder noise filtering, and Microsoft Presidio PII scrubbing with refusal citation zeroing!

---

## 📁 Project Structure

```text
app/
├── routers/          # API route handlers (chat, admin, auth, sessions)
├── services/         # Business logic layer (chat, feedback)
├── engine/           # RAG pipeline (retrieval, reranking, caching, memory)
├── graph/            # LangGraph agentic workflow
├── guardrails/       # Input validation and output safety
├── auth/             # Async PostgreSQL/SQLite ORM, JWT auth & user store
├── core/             # Config, logging, LLM factory, dependencies
└── observability/    # Prometheus metrics and monitoring
tests/                # Unit, integration, and evaluation tests
frontend/             # React frontend (Vite + Tailwind + Zustand) 🎨
```

## 🧩 Tech Stack

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110-009688?logo=fastapi)
![LangGraph](https://img.shields.io/badge/LangGraph-Self--RAG-orange?logo=langchain)
![Qdrant](https://img.shields.io/badge/Qdrant-Vector%20DB-red?logo=qdrant)
![Redis](https://img.shields.io/badge/Redis-Session%20%26%20Cache-DC382D?logo=redis)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql)
![React](https://img.shields.io/badge/React-18.2-61DAFB?logo=react)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker)
![Guardrails](https://img.shields.io/badge/Guardrails%20AI-Security-green)
![RAGAS](https://img.shields.io/badge/RAGAS-Evaluation-purple)
![Cohere](https://img.shields.io/badge/Cohere-Reranking-6c47ff?logo=cohere)

---

## 🏗️ System Architecture

<div align="center">
  <img src="./docs/images/system_architecture_mermaid.png" alt="Agentic Support Copilot Production System Architecture" width="95%">
  <p><em>End-to-End Multi-Container Production Architecture: Caddy TLS, React/Nginx, FastAPI Gateway, Dual-Tier Cross-Encoder Semantic Cache, Qdrant Hybrid Search, PostgreSQL 16 Persistence, LangGraph Self-Correcting RAG, and Arq Background Workers. (<a href="./docs/images/system_architecture.mmd">Mermaid Source</a>)</em></p>
</div>

## 🕸️ LangGraph State Machine

<div align="center">
  <img src="./langgraph_architecture.png" alt="LangGraph Architecture Flow" width="460">
  <p><em>LangGraph State Graph: Optimistic routing (&gt;= 0.88), document relevance grading, OOD refusal / Tavily fallback, and self-correcting groundedness loops.</em></p>
</div>

---

## 💫 Core Architectural Highlights

1. ⚡ **Speculative Retrieval with Similarity-Based Routing:**
   - Routes requests dynamically across specialized models: fast path (`google/gemini-2.0-flash-lite-preview-02-05`), default reasoning (`deepseek/deepseek-v4-flash`), and complex problem solving (`deepseek/deepseek-r1`) via OpenRouter / AICredits.
2. 🧠 **Dual-Tier Redis Semantic Cache (Vector Scan + Bidirectional Cross-Encoder):**
   - Pre-warms common FAQs from `datasets/golden_qa.csv` into Redis for fast cache lookups (`~50 ms` on cache hits vs. `~1,850 ms+` full RAG).
   - **Tier A (Vector Candidate Scan):** Filters cached queries with cosine similarity `>= 0.88`.
   - **Tier B (Bidirectional Cross-Encoder Precision Gate):** Evaluates `min(CE(q, c), CE(c, q)) >= 0.75` using `BAAI/bge-reranker-base` off the event loop (`asyncio.to_thread`), rejecting asymmetric semantic cache bleed (e.g., *MP4* vs. general upload formats, *Error 500* vs. *Error 404*).
   - Manages multi-turn conversation memory with coreference resolution for flawless dialogue flow.
3. 🎯 **Cohere & FlashRank Hybrid Reranking:**
   - Combines dense (`BAAI/bge-small-en-v1.5`) and sparse (`Qdrant/bm25`) embeddings with automatic reranking via **Cohere ClientV2** or local CPU-only **FlashRank**.
   - Replaces slow LLM relevance grading for maximum efficiency.
4. 🛤️ **Speculative Dual-Path Retrieval:**
   - Uses `asyncio.gather()` to execute multi-turn query condensation concurrently with raw vector search.
5. 👷 **Arq Asynchronous Background Workers:**
   - Heavy tasks such as document ingestion, chunking, and vector indexing are offloaded to Redis-backed **Arq workers**, keeping the API non-blocking and highly responsive!
6. 💯 **Answer Confidence Scoring:**
   - The Self-RAG pipeline calculates numerical confidence scores for every generated response, automatically triggering fallback generation or flagging low-confidence answers for human review.
7. 🛡️ **3-Tier Production Guardrails & Hallucination Redaction:**
   - **Tier 1 (Pre-Retrieval Heuristics & AI Safety):** Combines sub-millisecond regex checks (`<2ms`) for prompt injections and out-of-domain queries with **Llama Guard 3** safety classification.
   - **Tier 2 (Cross-Encoder Noise Gate):** Reranks candidate chunks with Cohere v2 / FlashRank and enforces a strict `0.02` relevance cutoff to drop noise before context building.
   - **Tier 3 (Post-Generation Output Guardrail & PII Scrubbing):** Integrates **Microsoft Presidio** NLP anonymization alongside deterministic credential/secret scrubbing (`sk-...`, Bearer tokens, passwords).
   - **Refusal Citation Zeroing:** Automatically sets `sources = []` and strips citation tags on refusal generations to eliminate fake citations in the UI.
   - **Self-Correcting Hallucination Loop:** Evaluates groundedness via LLM-as-a-judge / NLI; retries up to 3 times in the background if ungrounded, and immediately redacts the response to a safe refusal message if max retries are reached.
8. 🗄️ **PostgreSQL Relational Persistence & Live RAG Telemetry:**
   - Runs **PostgreSQL 16** (`asyncpg`) in Docker Compose (with `sqlite+aiosqlite` local fallback for zero-setup dev/tests) to persist `users`, `chat_sessions`, `chat_messages`, `message_feedback`, `documents`, and `eval_runs` beyond Redis's 7-day TTL.
   - Streams response metadata (`X-Include-Meta: 1`) to the React UI so visitors can inspect cache hits, Cross-Encoder scores, LangGraph routing paths, latency, confidence, and cited snippets live.

---

## 📊 RAGAS Evaluation Results (55-Question Benchmark)

The copilot was evaluated against the full **55-question golden benchmark** (`datasets/golden_qa.csv`) across technical documentation queries, compound multi-topic questions, informal/slang phrasing, and adversarial edge cases using the **RAGAS framework**:

| Metric | Score | Target Standard | Assessment |
| :--- | :---: | :---: | :--- |
| **Faithfulness** | **0.8977** | > 0.80 | ✅ High factual grounding via Cite-to-Write + LLM-as-a-Judge |
| **Context Recall** | **0.9773** | > 0.85 | ✅ Multi-topic queries retrieved via RRF |
| **Answer Relevancy** | **0.8042** | > 0.75 | ✅ Direct, subject-anchored answers without filler |
| **Answer Correctness** | **0.8029** | > 0.70 | ✅ Accurate alignment with golden ground truth |
| **Context Precision** | **0.7386** | > 0.70 | ✅ Cross-encoder reranker filters out noisy chunks |

- **Total Questions Evaluated:** 55
- **Source Hit Rate:** 100% (1.000)
- **Average End-to-End Latency:** 3,823.31 ms
- **Out-of-Domain Guardrail Interceptions:** 11 / 11 (100.0%)

---

## ☁️ CPU-Friendly & Cloud-Ready Deployment

This stack is engineered to run cleanly on standard CPU cloud instances (e.g., AWS EC2 `t3.medium`) with zero GPU requirement:
- **API-Driven Generation:** Offloads heavy LLM generation and groundedness judging to OpenRouter, eliminating multi-GB GPU model hosting.
- **CPU-Optimized Retrieval & Verification:** Uses ONNX-based `FastEmbed` (`BAAI/bge-small-en-v1.5`) + `FlashRank` alongside CPU-only PyTorch (`torch==2.2.2+cpu`) for `BAAI/bge-reranker-base` Tier B cache verification.
- **Warm Container Cache:** `Dockerfile.backend` pre-bakes Cross-Encoder weights and persists Hugging Face / FastEmbed caches via Docker volumes (`huggingface_cache` and `./data`) for fast startup on AWS EC2.

---

<details>
<summary><b>⚡ Quick Start (Click to expand)</b></summary>

## ⚡ Quick Start

1. Clone and install:
   ```bash
   git clone https://github.com/Vineetiitg/Agentic-Support-Copilot.git
   cd Agentic-Support-Copilot
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
2. Setup environment:
   ```bash
   cp .env.example .env
   # Edit .env with your keys
   ```
3. Run with Docker Compose:
   ```bash
   docker compose up -d
   ```

</details>

<details>
<summary><b>🚀 Detailed Setup: Docker & Local (Click to expand)</b></summary>

## 🚀 How to Run the Project

You can run this project in two ways: **Option A (Docker Compose - Easiest)** or **Option B (Local Python Environment)**.

### Option A: Running with Docker Compose (Recommended)

1. **Configure Environment Variables:**
   Make sure your `.env` file exists in the root directory and contains your API keys:
   ```env
   PROJECT_NAME="Support Docs Copilot"
   OPENROUTER_API_KEY=your_api_key_here
   OPENROUTER_BASE_URL=https://aicredits.in/v1
   LLM_MODEL=deepseek/deepseek-v4-flash
   FAST_LLM_MODEL=google/gemini-2.0-flash-lite-preview-02-05
   SLOW_LLM_MODEL=deepseek/deepseek-r1
   
   # Vector Database & Retrieval Mode
   QDRANT_LOCATION=./qdrant_data
   COLLECTION_NAME=support_docs
   RETRIEVAL_MODE=dense
   RETRIEVAL_TOP_K=5
   
   # Reranking Config
   COHERE_API_KEY=your_cohere_key_here
   RERANKER_PROVIDER=auto
   RERANKER_MODEL=rerank-english-v3.0
   FLASHRANK_MODEL=ms-marco-TinyBERT-L-2-v2
   RERANKER_ENABLED=true
   RERANKER_TOP_N=3
   
   # Redis & Queue
   REDIS_URL=redis://redis:6379/0
   
   # Observability & Safety
   ENABLE_GUARDRAILS=true
   LLAMA_GUARD_ENABLED=false
   LLAMA_GUARD_MODEL=llama-guard-3-8b
   ENABLE_PRESIDIO=true
   ENABLE_RAG_EVAL=false
   LANGCHAIN_TRACING_V2=true
   LANGCHAIN_PROJECT="Support Docs Copilot"
   ```

2. **Build and Start the Cluster:**
   ```bash
   docker-compose up --build -d
   ```
   *Or using Make:*
   ```bash
   make build
   make up
   ```

3. **Ingest Sample Documentation:**
   Once the cluster is running, ingest the knowledge base documents into Qdrant:
   ```bash
   docker exec -it $(docker-compose ps -q backend) python -m app.engine.ingestion ingest
   ```
   *Or using Make:*
   ```bash
   make ingest
   ```

4. **Access the Application:**
   - 💬 **React Chat UI (Vite + Tailwind + Zustand):** Open [http://localhost:5173](http://localhost:5173) in your browser.
   - ⚡ **FastAPI Backend & Swagger Docs:** Open [http://localhost:8000/docs](http://localhost:8000/docs).
   - 🗄️ **Qdrant Dashboard:** Open [http://localhost:6333/dashboard](http://localhost:6333/dashboard).

---

### Option B: Running Locally with Python (Without Docker)

1. **Start Qdrant & Redis:**
   Start Qdrant (`docker run -p 6333:6333 qdrant/qdrant`) and Redis (`docker run -p 6379:6379 redis:7-alpine`). Alternatively, configure `QDRANT_LOCATION=./qdrant_data` in `.env` for local disk storage.

2. **Activate Virtual Environment & Install Dependencies:**
   ```bash
   python -m venv venv
   venv\Scripts\activate      # On Windows
   # source venv/bin/activate # On macOS/Linux
   pip install -r requirements.txt
   ```

3. **Ingest Sample Documents:**
   ```bash
   python -m app.engine.ingestion ingest
   ```

4. **Start the Backend API Server:**
   In your first terminal:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```

5. **Start the React Frontend UI:**
   In a second terminal:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

---

</details>

## 📊 Running Benchmarks & Latency Tests

To test the system across all 5 architectural scenarios (cache hits, reranking speedups, speculative dual-path retrieval, and RAGAS evaluation analysis), execute the deep dry run benchmark suite:

```bash
python benchmark.py
```
*Or inside the Docker container:*
```bash
docker exec -it $(docker-compose ps -q backend) python benchmark.py
```

---

## 🛠️ Makefile Commands

```bash
make build       # Build lightweight Docker images
make up          # Start Qdrant, Redis, Backend API, Arq Worker, and React UI
make ingest      # Ingest documentation into Qdrant inside the container
make test        # Run pytest test suite inside the container
make eval        # Run RAGAS evaluation against golden dataset
make benchmark   # Run the 5-case architectural latency & readiness benchmark
make logs        # View live cluster logs
make down        # Tear down cluster and free ports
```

---

## 🔐 Authentication & Guardrails

- **JWT Authentication & Persistent Accounts:** Protected endpoints require OAuth2 Bearer Tokens via `/auth/login` or `/auth/register` backed by PostgreSQL/SQLite (`users` table, seeded demo accounts: `admin / admin123` and `user / user123`). The React login page comes pre-filled with 1-click Demo Admin access.
- **Persistent Feedback & Eval Audit:** `/chat/feedback` persists ratings to `message_feedback`, queryable via `GET /admin/feedback`; background RAGAS benchmarks record historical runs via `GET /admin/eval/history`.
- **Tier 1 Input Guardrails:** Fast `<2ms` regex inspection for prompt injections/out-of-domain queries, coupled with Llama Guard 3 classification and client rate limiting (30 req/min).
- **Tier 2 Retrieval Guardrails:** Cross-Encoder hard noise cutoff (`0.02`) discarding irrelevant context chunks before prompt construction.
- **Tier 3 Output Guardrails:** Microsoft Presidio NLP anonymization + regex credential scrubbers (API keys, tokens, passwords, emails, phones, SSNs) and programmatic refusal citation zeroing (`sources = []`).
- **Hallucination Redaction:** Background 3x retry loop with immediate output retraction if ungrounded claims persist.

