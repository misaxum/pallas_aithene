import os


def _bool(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


class Settings:
    opensearch_host: str = os.getenv("OPENSEARCH_HOST", "opensearch")
    opensearch_port: int = int(os.getenv("OPENSEARCH_PORT", "9200"))
    opensearch_use_ssl: bool = _bool("OPENSEARCH_USE_SSL", "false")
    opensearch_index: str = os.getenv("OPENSEARCH_INDEX", "gegenstaende")

    embedding_model: str = os.getenv(
        "EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    )
    embedding_dim: int = int(os.getenv("EMBEDDING_DIM", "384"))

    parliament_base_url: str = os.getenv("PARLIAMENT_BASE_URL", "https://www.parlament.gv.at")
    user_agent: str = os.getenv(
        "USER_AGENT",
        "Mozilla/5.0 (compatible; ParlamentSearchIndexer/1.0; +https://www.parlament.gv.at)",
    )

    index_gp_codes: list[str] = [
        c.strip() for c in os.getenv("INDEX_GP_CODES", "XXVIII").split(",") if c.strip()
    ]
    index_nrbr: list[str] = [
        c.strip() for c in os.getenv("INDEX_NRBR", "NR").split(",") if c.strip()
    ]
    index_concurrency: int = int(os.getenv("INDEX_CONCURRENCY", "5"))
    index_delay_ms: int = int(os.getenv("INDEX_DELAY_MS", "200"))
    index_limit: int = int(os.getenv("INDEX_LIMIT", "0"))  # 0 = no limit
    index_retries: int = int(os.getenv("INDEX_RETRIES", "3"))
    index_timeout_s: float = float(os.getenv("INDEX_TIMEOUT_S", "30"))
    # The showAll=true filter-list fetch returns everything in one response
    # (several MB, tens of thousands of rows), so it needs a much longer
    # per-request timeout than the small per-item detail fetches.
    index_showall_timeout_s: float = float(os.getenv("INDEX_SHOWALL_TIMEOUT_S", "120"))
    index_embed_batch_size: int = int(os.getenv("INDEX_EMBED_BATCH_SIZE", "64"))
    index_bulk_batch_size: int = int(os.getenv("INDEX_BULK_BATCH_SIZE", "1000"))

    # RAG mode: a small local model via Ollama answers questions grounded in
    # retrieved documents. Chosen for speed/cost over creativity — a small
    # instruct model at low temperature, not a big general-purpose one.
    ollama_host: str = os.getenv("OLLAMA_HOST", "ollama")
    ollama_port: int = int(os.getenv("OLLAMA_PORT", "11434"))
    rag_model: str = os.getenv("RAG_MODEL", "qwen2.5:3b-instruct")
    # Measured ~6 tokens/s for this 3B model on CPU (no GPU) — the biggest
    # speed lever isn't threading (explicit num_thread measured *slower*),
    # it's simply generating less text and feeding it less context.
    rag_context_docs: int = int(os.getenv("RAG_CONTEXT_DOCS", "4"))
    rag_snippet_chars: int = int(os.getenv("RAG_SNIPPET_CHARS", "350"))
    rag_max_tokens: int = int(os.getenv("RAG_MAX_TOKENS", "180"))
    rag_num_ctx: int = int(os.getenv("RAG_NUM_CTX", "2048"))
    rag_timeout_s: float = float(os.getenv("RAG_TIMEOUT_S", "120"))


settings = Settings()
