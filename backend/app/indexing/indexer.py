import asyncio
import json
import logging
import os
import time

from opensearchpy import helpers

from ..config import settings
from ..embeddings import embed_texts
from ..facets import invalidate_facet_fields_cache
from ..opensearch_client import get_client
from ..index_mapping import build_index_body
from ..search_service import invalidate_facets_cache
from . import progress
from .fetch import fetch_detail, fetch_filter_all, make_client
from .parse import build_column_index, build_document, parse_list_row

log = logging.getLogger("indexing.indexer")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

LOG_DIR = os.getenv("INDEX_LOG_DIR", "logs")


def ensure_index(recreate: bool = False) -> None:
    client = get_client()
    exists = client.indices.exists(index=settings.opensearch_index)
    if exists and recreate:
        log.info("deleting existing index %s (recreate requested)", settings.opensearch_index)
        client.indices.delete(index=settings.opensearch_index)
        exists = False
    if not exists:
        log.info("creating index %s", settings.opensearch_index)
        client.indices.create(index=settings.opensearch_index, body=build_index_body())
    invalidate_facet_fields_cache()
    invalidate_facets_cache()


async def fetch_all_list_rows(gp_codes: list[str] | None, nrbr: list[str], limit: int) -> list[dict]:
    progress.update(phase="listing", list_collected=0, total_known=None)
    async with make_client() as client:
        data = await fetch_filter_all(client, gp_codes, nrbr)

    total_count = data.get("count", 0)
    header = data.get("header") or []
    rows = data.get("rows") or []
    log.info("filter API (showAll) returned %s of %s reported rows for GP=%s NRBR=%s",
             len(rows), total_count, gp_codes or "ALLE", nrbr)

    colmap = build_column_index(header)
    entries = [parse_list_row(colmap, row) for row in rows]
    if limit:
        entries = entries[:limit]

    progress.update(total_known=len(entries) if limit else total_count, list_collected=len(entries))
    return entries


async def fetch_all_details(entries: list[dict], concurrency: int, delay_ms: int) -> dict[str, dict | None]:
    sem = asyncio.Semaphore(concurrency)
    results: dict[str, dict | None] = {}
    done_count = 0
    total = len(entries)
    lock = asyncio.Lock()

    async def worker(client, entry: dict):
        nonlocal done_count
        key = f"{entry['gp_code']}_{entry['ityp']}_{entry['inr']}"
        async with sem:
            detail = await fetch_detail(client, entry["url_path"])
            await asyncio.sleep(delay_ms / 1000)
        results[key] = detail
        async with lock:
            done_count += 1
            progress.update(details_done=done_count, details_total=total)
            if done_count % 100 == 0 or done_count == total:
                log.info("fetched details for %s/%s items", done_count, total)

    progress.update(phase="details", details_done=0, details_total=total)
    async with make_client() as client:
        await asyncio.gather(*(worker(client, e) for e in entries))
    return results


def embed_and_index(entries: list[dict], details: dict[str, dict | None]) -> dict:
    client = get_client()
    stats = {"indexed": 0, "detail_ok": 0, "detail_failed": 0, "failed_ids": []}
    total = len(entries)
    progress.update(phase="indexing", index_done=0, index_total=total)

    # Disabling refresh during the bulk load avoids rebuilding searchable
    # segments (incl. the HNSW graph) after every batch — a big win once
    # "total" is in the hundreds of thousands+. Restored to the default in
    # the finally block below regardless of how this ends.
    client.indices.put_settings(index=settings.opensearch_index, body={"index": {"refresh_interval": "-1"}})

    batch: list[dict] = []

    def flush(batch_docs: list[dict]):
        if not batch_docs:
            return
        texts = [d.pop("_semantic_text") for d in batch_docs]
        vectors = embed_texts(texts)
        for d, vec in zip(batch_docs, vectors):
            d["embedding"] = vec
        actions = [
            {"_op_type": "index", "_index": settings.opensearch_index, "_id": d["id"], "_source": d}
            for d in batch_docs
        ]
        success, errors = helpers.bulk(client, actions, raise_on_error=False)
        stats["indexed"] += success
        if errors:
            log.error("bulk index reported %s errors: %s", len(errors), errors[:3])

    try:
        for entry in entries:
            key = f"{entry['gp_code']}_{entry['ityp']}_{entry['inr']}"
            detail = details.get(key)
            if detail is not None:
                stats["detail_ok"] += 1
            else:
                stats["detail_failed"] += 1
                stats["failed_ids"].append(key)
            doc = build_document(entry, detail)
            batch.append(doc)
            if len(batch) >= settings.index_bulk_batch_size:
                flush(batch)
                progress.update(index_done=stats["indexed"], index_total=total)
                log.info("indexed %s/%s documents so far", stats["indexed"], len(entries))
                batch = []
        flush(batch)
        progress.update(index_done=stats["indexed"], index_total=total)
    finally:
        client.indices.put_settings(index=settings.opensearch_index, body={"index": {"refresh_interval": "1s"}})

    client.indices.refresh(index=settings.opensearch_index)
    return stats


async def run(
    gp_codes: list[str] | None = None,
    nrbr: list[str] | None = None,
    concurrency: int | None = None,
    delay_ms: int | None = None,
    limit: int | None = None,
    recreate_index: bool = False,
    all_gps: bool = False,
) -> dict:
    # all_gps takes priority and means "no GP_CODE restriction at all" (every
    # legislative period matching nrbr) — distinct from gp_codes=None/[]
    # falling back to the configured default, so it needs its own flag rather
    # than overloading an empty list.
    gp_codes = None if all_gps else (gp_codes or settings.index_gp_codes)
    nrbr = nrbr or settings.index_nrbr
    concurrency = concurrency or settings.index_concurrency
    delay_ms = delay_ms if delay_ms is not None else settings.index_delay_ms
    limit = limit if limit is not None else settings.index_limit

    # Caller is responsible for the progress.start()/already-running check —
    # that needs to happen synchronously at the call site (see cli.py / the
    # /api/admin/reindex handler) to avoid a race between concurrent triggers.
    if not progress.snapshot()["running"]:
        progress.start(gp_codes or ["ALLE"])

    t0 = time.time()
    try:
        ensure_index(recreate=recreate_index)

        log.info(
            "starting index run: gp_codes=%s nrbr=%s concurrency=%s delay_ms=%s limit=%s",
            gp_codes or "ALLE", nrbr, concurrency, delay_ms, limit,
        )

        entries = await fetch_all_list_rows(gp_codes, nrbr, limit)
        log.info("collected %s list entries, fetching details...", len(entries))

        details = await fetch_all_details(entries, concurrency, delay_ms)

        log.info("embedding + bulk indexing %s documents...", len(entries))
        stats = embed_and_index(entries, details)

        elapsed = time.time() - t0
        stats["total_entries"] = len(entries)
        stats["elapsed_seconds"] = round(elapsed, 1)
        log.info("index run complete: %s", stats)

        if stats["failed_ids"]:
            os.makedirs(LOG_DIR, exist_ok=True)
            path = os.path.join(LOG_DIR, "failed_items.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(stats["failed_ids"], f, ensure_ascii=False, indent=2)
            log.warning("%s items had no detail data (indexed with metadata only); ids written to %s",
                        len(stats["failed_ids"]), path)

        progress.finish(stats=stats)
        return stats
    except Exception as exc:
        log.exception("index run failed")
        progress.finish(error=str(exc))
        raise
