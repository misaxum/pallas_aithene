import time

from .config import settings
from .embeddings import embed_query
from .facets import discover_facet_fields, is_primary, label_for
from .opensearch_client import get_client
from .schemas import FacetBucket, FacetGroup, FacetsRequest, Hit, SearchRequest, SearchResponse, SuggestItem

SUGGEST_LIMIT = 6

# High enough that no facet in this dataset gets truncated — terms
# aggregations on a single-shard index are exact for whatever they return,
# so a generous size just means "show literally every distinct value",
# not an approximation.
FACET_AGG_SIZE = 10000
RRF_K = 60
HYBRID_WINDOW = 200

# get_facets() runs a `global` aggregation with one terms-agg per facet field
# over the whole (filtered) index on every call — cheap at a few 10k docs,
# but at 2M+ docs with high-cardinality fields (Schlagworte, Themen, EuroVoc)
# this becomes the dominant cost of the UI, dwarfing actual search latency.
# A short TTL cache keyed by the filter combination avoids recomputing
# identical requests (e.g. the facet bar re-rendering, several users browsing
# the same filter state) without meaningfully staling the counts. Cleared on
# reindex via invalidate_facets_cache().
_FACETS_CACHE_TTL_SECONDS = 20
_facets_cache: dict[tuple, tuple[float, tuple]] = {}


def invalidate_facets_cache() -> None:
    _facets_cache.clear()


def _facets_cache_key(filters: dict[str, list[str]] | None, date_from: str | None, date_to: str | None) -> tuple:
    filters_key = tuple(sorted((field, tuple(sorted(values))) for field, values in (filters or {}).items()))
    return (filters_key, date_from, date_to)


def _clauses_from_filters(
    filters: dict[str, list[str]] | None,
    date_from: str | None,
    date_to: str | None,
    allowed_fields: set[str],
    exclude_field: str | None = None,
) -> list[dict]:
    clauses: list[dict] = []
    for field, values in (filters or {}).items():
        if field == exclude_field or field not in allowed_fields or not values:
            continue
        clauses.append({"terms": {field: values}})
    if date_from or date_to:
        rng = {}
        if date_from:
            rng["gte"] = date_from
        if date_to:
            rng["lte"] = date_to
        clauses.append({"range": {"datum": rng}})
    return clauses


def _build_filter_clauses(req: SearchRequest, allowed_fields: set[str]) -> list[dict]:
    return _clauses_from_filters(req.filters, req.date_from, req.date_to, allowed_fields)


def _filter_clause(clauses: list[dict]) -> dict:
    return {"bool": {"filter": clauses}} if clauses else {"match_all": {}}


def _source_to_hit(source: dict, doc_id: str, score: float | None, snippet: str | None = None) -> Hit:
    return Hit(
        id=doc_id,
        url=source.get("url", ""),
        title=source.get("title", ""),
        description=source.get("description", ""),
        snippet=snippet,
        art=source.get("art", ""),
        status_code=source.get("status_code", ""),
        zitation=source.get("zitation", ""),
        datum=source.get("datum"),
        fraktionen=source.get("fraktionen") or [],
        score=score,
    )


def _best_snippet(highlight: dict | None) -> str | None:
    if not highlight:
        return None
    for field in ("description", "full_text", "title"):
        if field in highlight and highlight[field]:
            return highlight[field][0]
    return None


def get_facets(req: FacetsRequest | None = None) -> tuple[int, list[FacetGroup], bool]:
    """Contextual facet counts: each field's buckets are computed with every
    OTHER active filter applied (but not its own), so picking a value in one
    facet refreshes the counts shown for every other facet without making its
    own currently-selected options collapse to zero."""
    client = get_client()
    fields = discover_facet_fields(client)
    filters = req.filters if req else {}
    date_from = req.date_from if req else None
    date_to = req.date_to if req else None

    if not fields:
        return 0, [], True

    cache_key = _facets_cache_key(filters, date_from, date_to)
    now = time.monotonic()
    cached = _facets_cache.get(cache_key)
    if cached is not None and now - cached[0] < _FACETS_CACHE_TTL_SECONDS:
        return cached[1]
    if len(_facets_cache) > 1000:
        # Bound memory growth from distinct filter combinations over a long
        # server uptime — drop anything already past its TTL.
        for key, (cached_at, _) in list(_facets_cache.items()):
            if now - cached_at >= _FACETS_CACHE_TTL_SECONDS:
                del _facets_cache[key]

    # A plain "query": {...} narrows the whole request, including whatever
    # sub-aggregations run inside it — so a per-field "exclude this field's
    # own filter" aggregation can never undo filtering the outer query
    # already applied. The fix is a "global" aggregation: it resets the
    # aggregation scope back to the entire index, and every facet (plus the
    # matching-total count) then applies its OWN filter clauses from scratch.
    field_set = set(fields)
    inner_aggs = {
        "matching_total": {
            "filter": _filter_clause(_clauses_from_filters(filters, date_from, date_to, field_set)),
        },
    }
    for field in fields:
        other_clauses = _clauses_from_filters(filters, date_from, date_to, field_set, exclude_field=field)
        inner_aggs[field] = {
            "filter": _filter_clause(other_clauses),
            "aggs": {"values": {"terms": {"field": field, "size": FACET_AGG_SIZE}}},
        }

    body = {
        "size": 0,
        "query": {"match_all": {}},
        "aggs": {"all": {"global": {}, "aggs": inner_aggs}},
    }
    resp = client.search(index=settings.opensearch_index, body=body)
    scope = resp["aggregations"]["all"]
    total = scope["matching_total"]["doc_count"]

    groups: list[FacetGroup] = []
    overall_complete = True
    for field in fields:
        values_agg = scope[field]["values"]
        buckets = [FacetBucket(key=b["key"], doc_count=b["doc_count"]) for b in values_agg.get("buckets", [])]
        complete = values_agg.get("sum_other_doc_count", 0) == 0
        if not complete:
            overall_complete = False
        if buckets:
            groups.append(
                FacetGroup(
                    field=field,
                    label=label_for(field),
                    buckets=buckets,
                    complete=complete,
                    primary=is_primary(field),
                )
            )

    result = (total, groups, overall_complete)
    _facets_cache[cache_key] = (now, result)
    return result


def _fulltext_query_body(req: SearchRequest, clauses: list[dict], size: int, frm: int) -> dict:
    if req.query.strip():
        must = [
            {
                "multi_match": {
                    "query": req.query,
                    "fields": ["title^3", "description^2", "full_text", "zitation.text"],
                    "type": "best_fields",
                    "operator": "and",
                    "fuzziness": "AUTO",
                }
            }
        ]
        sort = ["_score"]
    else:
        must = [{"match_all": {}}]
        sort = [{"datum": "desc"}]
    return {
        "query": {"bool": {"must": must, "filter": clauses}},
        "highlight": {
            "pre_tags": ["<mark>"],
            "post_tags": ["</mark>"],
            "fields": {
                "title": {},
                "description": {"fragment_size": 200, "number_of_fragments": 1},
                "full_text": {"fragment_size": 200, "number_of_fragments": 1},
            },
        },
        "from": frm,
        "size": size,
        "sort": sort,
        "track_total_hits": True,
    }


def fulltext_search(req: SearchRequest) -> SearchResponse:
    client = get_client()
    allowed_fields = set(discover_facet_fields(client))
    clauses = _build_filter_clauses(req, allowed_fields)
    frm = (req.page - 1) * req.pagesize
    body = _fulltext_query_body(req, clauses, req.pagesize, frm)

    started = time.time()
    resp = client.search(index=settings.opensearch_index, body=body)
    took_ms = int((time.time() - started) * 1000)

    hits = [
        _source_to_hit(h["_source"], h["_id"], h.get("_score"), _best_snippet(h.get("highlight")))
        for h in resp["hits"]["hits"]
    ]
    return SearchResponse(
        mode="fulltext",
        total=resp["hits"]["total"]["value"],
        page=req.page,
        pagesize=req.pagesize,
        took_ms=took_ms,
        hits=hits,
    )


def semantic_search(req: SearchRequest) -> SearchResponse:
    client = get_client()
    allowed_fields = set(discover_facet_fields(client))
    clauses = _build_filter_clauses(req, allowed_fields)
    frm = (req.page - 1) * req.pagesize
    k = max(frm + req.pagesize + 20, 100)
    vector = embed_query(req.query) if req.query.strip() else None

    if vector is None:
        return SearchResponse(mode="semantic", total=0, page=req.page, pagesize=req.pagesize, took_ms=0, hits=[])

    body = {
        "query": {
            "bool": {
                "must": [{"knn": {"embedding": {"vector": vector, "k": k}}}],
                "filter": clauses,
            }
        },
        "from": frm,
        "size": req.pagesize,
        "track_total_hits": True,
    }

    started = time.time()
    resp = client.search(index=settings.opensearch_index, body=body)
    took_ms = int((time.time() - started) * 1000)

    hits = [_source_to_hit(h["_source"], h["_id"], h.get("_score")) for h in resp["hits"]["hits"]]
    return SearchResponse(
        mode="semantic",
        total=resp["hits"]["total"]["value"],
        page=req.page,
        pagesize=req.pagesize,
        took_ms=took_ms,
        hits=hits,
    )


def hybrid_search(req: SearchRequest) -> SearchResponse:
    client = get_client()
    allowed_fields = set(discover_facet_fields(client))
    clauses = _build_filter_clauses(req, allowed_fields)
    started = time.time()

    ft_body = _fulltext_query_body(req, clauses, HYBRID_WINDOW, 0)
    ft_resp = client.search(index=settings.opensearch_index, body=ft_body)
    ft_hits = ft_resp["hits"]["hits"]

    sem_hits = []
    if req.query.strip():
        vector = embed_query(req.query)
        sem_body = {
            "query": {
                "bool": {
                    "must": [{"knn": {"embedding": {"vector": vector, "k": HYBRID_WINDOW}}}],
                    "filter": clauses,
                }
            },
            "from": 0,
            "size": HYBRID_WINDOW,
        }
        sem_resp = client.search(index=settings.opensearch_index, body=sem_body)
        sem_hits = sem_resp["hits"]["hits"]

    # Reciprocal Rank Fusion across the two ranked lists.
    scores: dict[str, float] = {}
    source_map: dict[str, dict] = {}
    highlight_map: dict[str, dict] = {}
    for rank_list in (ft_hits, sem_hits):
        for rank, h in enumerate(rank_list, start=1):
            doc_id = h["_id"]
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (RRF_K + rank)
            source_map[doc_id] = h["_source"]
            if h.get("highlight"):
                highlight_map[doc_id] = h["highlight"]

    ranked_ids = sorted(scores.keys(), key=lambda i: -scores[i])
    total = len(ranked_ids)
    frm = (req.page - 1) * req.pagesize
    page_ids = ranked_ids[frm : frm + req.pagesize]

    hits = [
        _source_to_hit(source_map[i], i, scores[i], _best_snippet(highlight_map.get(i)))
        for i in page_ids
    ]
    took_ms = int((time.time() - started) * 1000)

    return SearchResponse(
        mode="hybrid",
        total=total,
        page=req.page,
        pagesize=req.pagesize,
        took_ms=took_ms,
        hits=hits,
    )


def metadata_search(req: SearchRequest) -> SearchResponse:
    client = get_client()
    allowed_fields = set(discover_facet_fields(client))
    clauses = _build_filter_clauses(req, allowed_fields)
    query = {"bool": {"filter": clauses}} if clauses else {"match_all": {}}
    frm = (req.page - 1) * req.pagesize

    body = {
        "query": query,
        "from": frm,
        "size": req.pagesize,
        "sort": [{"datum": "desc"}],
        "track_total_hits": True,
    }

    started = time.time()
    resp = client.search(index=settings.opensearch_index, body=body)
    took_ms = int((time.time() - started) * 1000)

    hits = [_source_to_hit(h["_source"], h["_id"], None) for h in resp["hits"]["hits"]]

    return SearchResponse(
        mode="metadata",
        total=resp["hits"]["total"]["value"],
        page=req.page,
        pagesize=req.pagesize,
        took_ms=took_ms,
        hits=hits,
    )


def search(req: SearchRequest) -> SearchResponse:
    if req.mode == "fulltext":
        return fulltext_search(req)
    if req.mode == "semantic":
        return semantic_search(req)
    if req.mode == "hybrid":
        return hybrid_search(req)
    return metadata_search(req)


def suggest_text(query: str, limit: int = SUGGEST_LIMIT) -> list[SuggestItem]:
    """Title/text typeahead suggestions as you type. match_bool_prefix
    matches every completed word normally and prefix-matches the last
    (still-being-typed) word — the standard OpenSearch/Elasticsearch pattern
    for this, no special field mapping required."""
    query = query.strip()
    if not query:
        return []

    client = get_client()
    body = {
        "size": limit,
        "query": {"match_bool_prefix": {"title": {"query": query}}},
        "_source": ["title", "url", "art", "zitation", "datum"],
    }
    resp = client.search(index=settings.opensearch_index, body=body)
    return [
        SuggestItem(
            id=h["_id"],
            title=h["_source"].get("title", ""),
            url=h["_source"].get("url", ""),
            art=h["_source"].get("art", ""),
            zitation=h["_source"].get("zitation", ""),
            datum=h["_source"].get("datum"),
        )
        for h in resp["hits"]["hits"]
    ]
