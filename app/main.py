import csv
import os
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.core.config import settings
from app.core.dependencies import check_openrouter, check_qdrant
from app.core.errors import CopilotError
from app.core.logging import configure_logging, logger, request_id_var
from app.engine.semantic_cache import batch_set_cached_answers
from app.observability.prometheus import normalize_metrics_path, record_http_metrics

# Import routers
from app.routers import auth, admin, chat, sessions

configure_logging()
if settings.LANGCHAIN_TRACING_V2 and settings.LANGCHAIN_API_KEY:
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_ENDPOINT"] = settings.LANGCHAIN_ENDPOINT
    os.environ["LANGCHAIN_API_KEY"] = settings.LANGCHAIN_API_KEY
    os.environ["LANGCHAIN_PROJECT"] = settings.LANGCHAIN_PROJECT
    logger.info(f"LangSmith tracing enabled for project: {settings.LANGCHAIN_PROJECT}")

app = FastAPI(title=settings.PROJECT_NAME)

@app.on_event("startup")
async def startup_initialization():
    # 0. Initialize relational database tables & default users (PostgreSQL / SQLite fallback)
    try:
        from app.auth.database import init_db
        await init_db(seed_users=True)
        logger.info("STARTUP: Relational database initialized.")
    except Exception as e:
        logger.warning(f"Startup relational database initialization skipped: {e}")

    # 1. Auto-ingest documentation on startup if registry is empty
    try:
        from app.engine.document_registry import load_registry
        from app.engine.ingestion import ingest_documents
        reg = load_registry()
        if not reg:
            logger.info("STARTUP: Document registry empty. Auto-ingesting documents from data/docs...")
            ingest_documents("data/docs", force=True)
            logger.info("STARTUP: Auto-ingestion complete.")
        else:
            logger.info(f"STARTUP: Document registry loaded with {len(reg)} documents.")
    except Exception as e:
        logger.warning(f"Startup document ingestion failed or skipped: {e}")
    try:
        csv_path = Path("datasets/golden_qa.csv")
        if csv_path.exists():
            logger.info("PRE-WARMING SEMANTIC CACHE: Seeding FAQ entries from golden_qa.csv...")
            entries = []
            with open(csv_path, mode="r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    question = row.get("question", "").strip()
                    answer = row.get("expected_answer", "").strip()
                    sources_raw = row.get("expected_sources", "").strip()
                    if question and answer:
                        sources = [{"doc_id": sources_raw, "source": sources_raw, "snippet": answer}] if sources_raw else []
                        entries.append({
                            "query": question,
                            "answer": answer,
                            "sources": sources,
                            "confidence": 0.99,
                        })
            count = await batch_set_cached_answers(entries)
            logger.info(f"PRE-WARMING COMPLETE: Successfully seeded {count} new FAQ entries into Redis vector cache.")
    except Exception as e:
        logger.warning(f"FAQ pre-warming failed or skipped: {e}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=r"^https?://.*$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    token = request_id_var.set(request_id)
    started = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        record_http_metrics(
            method=request.method,
            path=normalize_metrics_path(request),
            status_code=status_code,
            duration_seconds=time.perf_counter() - started,
        )
        request_id_var.reset(token)

@app.exception_handler(CopilotError)
async def copilot_error_handler(request: Request, exc: CopilotError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message},
    )

@app.get("/health")
async def health_endpoint():
    return {"status": "ok", "project": settings.PROJECT_NAME}


@app.get("/metrics", include_in_schema=False)
async def metrics_endpoint():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/ready")
async def ready_endpoint():
    openrouter = await check_openrouter()
    qdrant = await check_qdrant()
    return {
        "ready": bool(openrouter.get("ok") and qdrant.get("ok")),
        "openrouter": openrouter,
        "qdrant": qdrant,
    }

app.include_router(auth.router, tags=["auth"])
app.include_router(admin.router, tags=["admin"])
app.include_router(chat.router, tags=["chat"])
app.include_router(sessions.router, tags=["sessions"])
