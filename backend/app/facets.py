import time

from .config import settings
from .index_mapping import FACET_BLOCKLIST, FIELD_LABELS, PRIORITY_FACETS

_CACHE_TTL_SECONDS = 30
_cache: dict = {"fields": None, "at": 0.0}


def humanize(field: str) -> str:
    return field.replace("_", " ").strip().title()


def label_for(field: str) -> str:
    return FIELD_LABELS.get(field, humanize(field))


def is_primary(field: str) -> bool:
    return field in PRIORITY_FACETS


def invalidate_facet_fields_cache() -> None:
    _cache["fields"] = None


def discover_facet_fields(client) -> list[str]:
    """Any top-level keyword field in the live mapping becomes a facet,
    except a small blocklist of identifiers/high-cardinality fields. This is
    computed from the mapping itself (not a hardcoded list) so new indexed
    fields show up as facets automatically.

    The mapping rarely changes (only on reindex), so this is cached briefly —
    otherwise every search/facets request pays for an extra get_mapping
    round-trip to OpenSearch."""
    now = time.monotonic()
    if _cache["fields"] is not None and now - _cache["at"] < _CACHE_TTL_SECONDS:
        return _cache["fields"]

    mapping = client.indices.get_mapping(index=settings.opensearch_index)
    props = mapping[settings.opensearch_index]["mappings"]["properties"]
    fields = [
        name
        for name, spec in props.items()
        if spec.get("type") == "keyword" and name not in FACET_BLOCKLIST
    ]

    def sort_key(f: str):
        try:
            return (0, PRIORITY_FACETS.index(f))
        except ValueError:
            return (1, f)

    fields = sorted(fields, key=sort_key)
    _cache["fields"] = fields
    _cache["at"] = now
    return fields
