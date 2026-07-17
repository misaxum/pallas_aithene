from .config import settings

# Keyword fields that are internal identifiers / too high-cardinality to be
# useful as facets. Everything else of type "keyword" in the mapping is
# surfaced as a facet automatically — see facets.py for the discovery logic.
FACET_BLOCKLIST = {
    "id",
    "url",
    "personen",
    "wentry_id",
    "zitation",  # near-unique per document (e.g. "6622/J"), not a category
}

# Optional human-friendly labels. Any keyword field not listed here still
# becomes a facet, just with a humanized fallback label (see facets.py).
FIELD_LABELS = {
    "gp_code": "Gesetzgebungsperiode",
    "nrbr": "Kammer (NR/BR)",
    "ityp": "Interner Typ-Code",
    "art_code": "Art (Code)",
    "art": "Art",
    "status_code": "Status (Code)",
    "doktyp": "Dokumenttyp",
    "phase_code": "Phase",
    "fraktionen": "Fraktion",
    "themen": "Themen",
    "schlagworte": "Schlagworte",
    "eurovoc": "EuroVoc",
    "zukz": "Zusatzkennzeichen",
    "zust": "Zuständigkeit",
    "vhg": "Verhandlung (VHG)",
    "vhg2": "Verhandlung (VHG2)",
    "gruppe": "Gruppe",
    "vote": "Abstimmungsergebnis",
}

# Facets shown expanded by default in the UI; anything else dynamic still
# shows up, just collapsed. Purely cosmetic — never gates what's filterable.
PRIORITY_FACETS = [
    "art",
    "status_code",
    "fraktionen",
    "doktyp",
    "themen",
    "schlagworte",
]


def build_index_body() -> dict:
    return {
        "settings": {
            "index": {
                "knn": True,
                # 1 shard was fine for ~22k docs. A single shard both caps
                # search parallelism to one core's worth of segment scanning
                # and, once the index grows past the usual ~30-50GB/shard
                # sweet spot, makes merges and kNN graph builds unwieldy.
                # 3 spreads that out while staying reasonable for a
                # single-node dev cluster (no cross-node rebalancing to lose).
                "number_of_shards": 3,
                "number_of_replicas": 0,
            },
            "analysis": {
                "analyzer": {
                    "default": {"type": "german"},
                }
            },
        },
        "mappings": {
            "properties": {
                "id": {"type": "keyword"},
                "url": {"type": "keyword"},
                "gp_code": {"type": "keyword"},
                "nrbr": {"type": "keyword"},
                "ityp": {"type": "keyword"},
                "inr": {"type": "integer"},
                "zitation": {
                    "type": "keyword",
                    "copy_to": "full_text",
                    "fields": {"text": {"type": "text"}},
                },
                "datum": {"type": "date"},
                "art_code": {"type": "keyword"},
                "art": {
                    "type": "keyword",
                    "copy_to": "full_text",
                    "fields": {"text": {"type": "text", "analyzer": "german"}},
                },
                "status_code": {"type": "keyword"},
                "phase_code": {"type": "keyword"},
                "doktyp": {"type": "keyword"},
                "zukz": {"type": "keyword"},
                "zust": {"type": "keyword"},
                "vhg": {"type": "keyword"},
                "vhg2": {"type": "keyword"},
                "gruppe": {"type": "keyword"},
                "vote": {"type": "keyword"},
                "vote_yes": {"type": "integer"},
                "vote_no": {"type": "integer"},
                "vote_text": {"type": "text", "analyzer": "german", "copy_to": "full_text"},
                "vote_comment": {"type": "text", "analyzer": "german", "copy_to": "full_text"},
                "rss_desc": {"type": "text", "analyzer": "german", "copy_to": "full_text"},
                "wentry_id": {"type": "keyword"},
                "title": {
                    "type": "text",
                    "analyzer": "german",
                    "copy_to": "full_text",
                    "fields": {"keyword": {"type": "keyword", "ignore_above": 1024}},
                },
                "description": {
                    "type": "text",
                    "analyzer": "german",
                    "copy_to": "full_text",
                },
                "fraktionen": {"type": "keyword"},
                "personen": {"type": "keyword"},
                "personen_namen": {
                    "type": "text",
                    "analyzer": "german",
                    "copy_to": "full_text",
                },
                "themen": {"type": "keyword"},
                "schlagworte": {"type": "keyword"},
                "eurovoc": {"type": "keyword"},
                "stages": {
                    "type": "nested",
                    "properties": {
                        "date": {"type": "keyword"},
                        "text": {
                            "type": "text",
                            "analyzer": "german",
                            "copy_to": "full_text",
                        },
                        "priority": {"type": "integer"},
                    },
                },
                "documents": {
                    "type": "nested",
                    "properties": {
                        "group_title": {
                            "type": "text",
                            "analyzer": "german",
                            "copy_to": "full_text",
                        },
                        "title": {"type": "text", "analyzer": "german"},
                        "link": {"type": "keyword"},
                        "doc_type": {"type": "keyword"},
                    },
                },
                "full_text": {"type": "text", "analyzer": "german"},
                "embedding": {
                    "type": "knn_vector",
                    "dimension": settings.embedding_dim,
                    "method": {
                        "name": "hnsw",
                        "engine": "lucene",
                        "space_type": "cosinesimil",
                        "parameters": {"ef_construction": 128, "m": 24},
                    },
                },
                "last_synced": {"type": "date", "ignore_malformed": True},
                "detail_ok": {"type": "boolean"},
                "indexed_at": {"type": "date"},
            }
        },
    }
