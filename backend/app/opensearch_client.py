from functools import lru_cache

from opensearchpy import OpenSearch

from .config import settings


@lru_cache(maxsize=1)
def get_client() -> OpenSearch:
    return OpenSearch(
        hosts=[{"host": settings.opensearch_host, "port": settings.opensearch_port}],
        http_compress=True,
        use_ssl=settings.opensearch_use_ssl,
        verify_certs=False,
        ssl_show_warn=False,
        timeout=30,
    )
