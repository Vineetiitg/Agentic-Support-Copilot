from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "Support Docs Copilot"
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://localhost:8501",
    ]
    
    # OpenRouter / LPU LLM Config
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    LLM_MODEL: str = "deepseek/deepseek-v4-flash"
    FAST_LLM_MODEL: str = "google/gemini-2.0-flash-lite-preview-02-05"
    FAST_LLM_API_KEY: str = ""
    FAST_LLM_BASE_URL: str = ""
    SLOW_LLM_MODEL: str = "deepseek/deepseek-r1"
    
    # Qdrant Vector DB Config
    QDRANT_URL: str = ""
    QDRANT_LOCATION: str = "./qdrant_data"
    COLLECTION_NAME: str = "support_docs"
    DATA_DIR: str = "data/docs"
    
    # Redis & Queue Config
    REDIS_URL: str = "redis://redis:6379/0"

    # Relational Database Config (PostgreSQL in Docker/Prod, SQLite fallback locally)
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/copilot.db"
    
    # Cohere API Config (for Document Ranking and Relevance Grading)
    COHERE_API_KEY: str = ""

    # Embeddings & Reranker Config
    DENSE_EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    SPARSE_EMBEDDING_MODEL: str = "Qdrant/bm25"
    RERANKER_PROVIDER: str = "flashrank"  # "flashrank" (fast local ONNX, t2.micro safe), "cohere", or "auto"
    RERANKER_MODEL: str = "rerank-english-v3.0"
    FLASHRANK_MODEL: str = "ms-marco-TinyBERT-L-2-v2"

    # Retrieval Config
    RETRIEVAL_MODE: str = "hybrid"
    RETRIEVAL_TOP_K: int = 6
    RERANKER_TOP_N: int = 5
    RERANKER_ENABLED: bool = True
    MIN_RELEVANCE_SCORE: float = 0.20
    MAX_CONTEXT_CHARS: int = 12000

    # Timeouts
    LLM_TIMEOUT_SECONDS: float = 20.0
    LLM_CONNECT_TIMEOUT_SECONDS: float = 5.0
    QDRANT_TIMEOUT_SECONDS: int = 5
    WEB_SEARCH_TIMEOUT_SECONDS: float = 6.0

    # Chunking Config
    CHUNK_SIZE: int = 750
    CHUNK_OVERLAP: int = 100

    # Semantic Cache & Tier B Bleed Verifier
    CACHE_SIMILARITY_THRESHOLD: float = 0.88
    CACHE_CROSS_ENCODER_ENABLED: bool = True
    CACHE_VERIFIER_MODE: str = "lightweight"  # "lightweight" (zero-PyTorch, t2.micro safe) or "cross_encoder"
    CACHE_CROSS_ENCODER_MODEL: str = "BAAI/bge-reranker-base"
    CACHE_CROSS_ENCODER_THRESHOLD: float = 0.75

    # Runtime Safety
    # Guardrails Config
    ENABLE_GUARDRAILS: bool = True
    LLAMA_GUARD_ENABLED: bool = False
    LLAMA_GUARD_API_URL: str = "https://api.groq.com/openai/v1/chat/completions"
    LLAMA_GUARD_MODEL: str = "llama-guard-3-8b"
    LLAMA_GUARD_API_KEY: str = ""
    ENABLE_PII_REDACTION: bool = True
    PII_ALLOWLIST: list[str] = ["support@example.com", "1-800-555-0199"]
    ENABLE_RAG_EVAL: bool = False
    ENABLE_LLM_JUDGE: bool = True
    ENABLE_NLI_GROUNDEDNESS: bool = False
    NLI_MODEL: str = "cross-encoder/nli-deberta-v3-xsmall"
    ENABLE_SEMANTIC_OOD_ROUTER: bool = True
    SEMANTIC_OOD_MARGIN: float = -0.04
    ENABLE_SEMANTIC_INJECTION_GUARD: bool = True
    SEMANTIC_INJECTION_MIN_SIM: float = 0.68
    SEMANTIC_INJECTION_MARGIN: float = 0.06
    MAX_QUERY_LENGTH: int = 2000
    RATE_LIMIT_PER_MINUTE: int = 30
    
    # Web Search Fallback (Tavily)
    ENABLE_WEB_SEARCH: bool = False
    TAVILY_API_KEY: str = ""
    WEB_SEARCH_MAX_RESULTS: int = 3

    # Auth Config
    AUTH_ENABLED: bool = True
    SECRET_KEY: str = "09d25e094faa6ca2556c818166b7a9563b93f7099f6f0f4caa6cf63b88e8d3e7"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # LangSmith Tracing & Observability
    LANGCHAIN_TRACING_V2: bool = False
    LANGCHAIN_ENDPOINT: str = "https://api.smith.langchain.com"
    LANGCHAIN_API_KEY: str = ""
    LANGCHAIN_PROJECT: str = "Support Docs Copilot"

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
