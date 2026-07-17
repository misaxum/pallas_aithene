from functools import lru_cache

from .config import settings


@lru_cache(maxsize=1)
def get_model():
    # Imported lazily: importing sentence-transformers/torch at module load
    # time would slow down every process that touches this package (incl.
    # simple CLI invocations that never need it).
    from sentence_transformers import SentenceTransformer

    # transformers' "low_cpu_mem_usage" path initializes weights on a "meta"
    # device first and materializes them afterwards — under some memory
    # conditions that materialization is skipped, leaving meta tensors that
    # crash on `.to(device)` ("Cannot copy out of meta tensor; no data!").
    # It's intermittent (depends on free RAM at load time, e.g. when Ollama
    # models are also resident), so force plain eager loading instead of
    # chasing the exact trigger condition.
    return SentenceTransformer(settings.embedding_model, model_kwargs={"low_cpu_mem_usage": False})


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    model = get_model()
    vectors = model.encode(
        texts,
        batch_size=settings.index_embed_batch_size,
        show_progress_bar=False,
        normalize_embeddings=True,
        convert_to_numpy=True,
    )
    return vectors.tolist()


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]
