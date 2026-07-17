import asyncio
import logging
import os
import threading

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import settings
from .indexing import indexer, progress
from .opensearch_client import get_client
from .rag import stream_answer
from .schemas import FacetsRequest, FacetsResponse, SearchRequest, SearchResponse, SuggestResponse
from .search_service import get_facets, search, suggest_text

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app.main")

app = FastAPI(title="Parlament Gegenstände Suche")


@app.get("/api/health")
def health():
    try:
        client = get_client()
        info = client.cluster.health()
        index_exists = client.indices.exists(index=settings.opensearch_index)
        doc_count = 0
        last_indexed_at = None
        if index_exists:
            doc_count = client.count(index=settings.opensearch_index)["count"]
            if doc_count:
                agg = client.search(
                    index=settings.opensearch_index,
                    body={"size": 0, "aggs": {"max_indexed": {"max": {"field": "indexed_at"}}}},
                )
                last_indexed_at = agg["aggregations"]["max_indexed"].get("value_as_string")
        return {
            "opensearch_status": info.get("status"),
            "index_exists": index_exists,
            "doc_count": doc_count,
            "last_indexed_at": last_indexed_at,
        }
    except Exception as exc:  # noqa: BLE001 - surfaced to caller for diagnostics
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/facets", response_model=FacetsResponse)
def facets(req: FacetsRequest | None = None):
    total, groups, complete = get_facets(req)
    return FacetsResponse(total=total, facets=groups, facets_complete=complete)


@app.get("/api/suggest", response_model=SuggestResponse)
def suggest(q: str = ""):
    return SuggestResponse(items=suggest_text(q))


@app.post("/api/search", response_model=SearchResponse)
def do_search(req: SearchRequest):
    if req.pagesize < 1 or req.pagesize > 100:
        raise HTTPException(status_code=400, detail="pagesize must be between 1 and 100")
    if req.page < 1:
        raise HTTPException(status_code=400, detail="page must be >= 1")
    return search(req)


@app.post("/api/rag/ask")
async def rag_ask(req: SearchRequest):
    return StreamingResponse(
        stream_answer(req.query, req.filters, req.date_from, req.date_to),
        media_type="application/x-ndjson",
    )


class ReindexRequest(BaseModel):
    gp_codes: list[str] | None = None
    all_gps: bool = False
    nrbr: list[str] | None = None
    limit: int = 0
    concurrency: int | None = None
    delay_ms: int | None = None
    recreate_index: bool = False


def _run_indexer_in_thread(**kwargs):
    try:
        asyncio.run(indexer.run(**kwargs))
    except Exception:  # noqa: BLE001 - already recorded via progress.finish(error=...)
        log.exception("background index run raised")


@app.post("/api/admin/reindex")
def trigger_reindex(req: ReindexRequest):
    gp_codes = None if req.all_gps else (req.gp_codes or settings.index_gp_codes)
    if not progress.start(gp_codes or ["ALLE"]):
        raise HTTPException(status_code=409, detail="Ein Indexierungslauf läuft bereits.")

    thread = threading.Thread(
        target=_run_indexer_in_thread,
        kwargs=dict(
            gp_codes=gp_codes,
            nrbr=req.nrbr,
            concurrency=req.concurrency,
            delay_ms=req.delay_ms,
            limit=req.limit,
            recreate_index=req.recreate_index,
            all_gps=req.all_gps,
        ),
        daemon=True,
    )
    thread.start()
    return {"status": "started"}


@app.get("/api/admin/reindex/status")
def reindex_status():
    return progress.snapshot()


_static_dir = os.path.join(os.path.dirname(__file__), "..", "static")
if os.path.isdir(_static_dir):
    app.mount("/", StaticFiles(directory=_static_dir, html=True), name="static")
