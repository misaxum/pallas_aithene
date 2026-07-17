import json
import logging
from datetime import datetime, timezone
from typing import Any

log = logging.getLogger("indexing.parse")


def build_column_index(header: list[dict]) -> dict[str, int]:
    colmap: dict[str, int] = {}
    for i, h in enumerate(header):
        name = h.get("feld_name")
        if name:
            colmap[name] = i
    return colmap


def _json_list(val: Any) -> list[str]:
    if not val:
        return []
    if isinstance(val, list):
        return [str(v) for v in val]
    try:
        parsed = json.loads(val)
        if isinstance(parsed, list):
            return [str(v) for v in parsed]
    except (TypeError, ValueError):
        pass
    return []


def parse_list_row(colmap: dict[str, int], row: list) -> dict:
    def get(name: str, default=None):
        idx = colmap.get(name)
        if idx is None or idx >= len(row):
            return default
        val = row[idx]
        return val if val is not None else default

    gp_code = get("GP_CODE") or get("GP") or ""
    ityp = get("ITYP") or ""
    inr = get("INR") or ""

    return {
        "gp_code": gp_code,
        "nrbr": get("NRBR") or "",
        "ityp": ityp,
        "inr": _to_int(inr),
        "zitation": get("ZITATION") or "",
        "datum": _parse_date(get("DATUM_VON")),
        "art_code": get("ART") or "",
        "art": get("DOKTYP_LANG") or get("ART") or "",
        "status_code": str(get("STATUS")) if get("STATUS") is not None else "",
        "phase_code": get("PHASEN_BIS") or "",
        "doktyp": get("DOKTYP") or "",
        "title": get("PFAD") or "",
        "url_path": get("HIS_URL") or f"/gegenstand/{gp_code}/{ityp}/{inr}",
        "personen": _json_list(get("PAD_INTERN")),
        "fraktionen": _json_list(get("FRAK_CODE")),
        "themen": _json_list(get("THEMEN")),
        "schlagworte": _json_list(get("SW")),
        "eurovoc": _json_list(get("EUROVOC")),
        "last_synced": _parse_java_date(get("sysdate???")),
        "zukz": get("ZUKZ") or "",
        "zust": get("ZZZZ") or "",
        "vhg": get("VHG") or "",
        "vhg2": get("VHG2") or "",
        "gruppe": get("GRUPPE") or "",
        "vote": get("VOTE") or "",
        "vote_yes": _to_int(get("VOTE_YES")),
        "vote_no": _to_int(get("VOTE_NO")),
        "vote_text": get("VOTE_TEXT") or "",
        "vote_comment": get("VOTE_COMMENT") or "",
        "wentry_id": str(get("WENTRY_ID")) if get("WENTRY_ID") is not None else "",
        "rss_desc": get("RSS_DESC") or "",
    }


def _to_int(val) -> int | None:
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def _parse_date(val: str | None) -> str | None:
    if not val:
        return None
    return val


def _parse_java_date(val: str | None) -> str | None:
    # e.g. "Tue Jul 14 01:42:11 CEST 2026" — best-effort, non-fatal on failure.
    if not val:
        return None
    try:
        cleaned = val.replace("CEST", "+0200").replace("CET", "+0100")
        dt = datetime.strptime(cleaned, "%a %b %d %H:%M:%S %z %Y")
        return dt.astimezone(timezone.utc).isoformat()
    except ValueError:
        return None


def parse_detail(detail: dict) -> dict:
    content = detail.get("content") or {}

    stages = []
    for s in content.get("stages") or []:
        stages.append(
            {
                "date": s.get("date"),
                "text": s.get("text"),
                "priority": s.get("priority"),
            }
        )

    documents = []
    for group in content.get("documents") or []:
        group_title = group.get("title") or ""
        for d in group.get("documents") or []:
            documents.append(
                {
                    "group_title": group_title,
                    "title": group_title,
                    "link": d.get("link"),
                    "doc_type": d.get("type"),
                }
            )

    names = []
    personen_namen = []
    for n in content.get("names") or []:
        name = n.get("name") or ""
        names.append(
            {
                "funktion": n.get("funktext"),
                "name": name,
                "frak_code": n.get("frak_code"),
                "url": n.get("url"),
            }
        )
        if name:
            role = n.get("funktext")
            personen_namen.append(f"{role}: {name}" if role else name)

    return {
        "description": content.get("description") or "",
        "title": content.get("title") or "",
        "zitation": content.get("zitation") or "",
        "stages": stages,
        "documents": documents,
        "names": names,
        "personen_namen": personen_namen,
    }


def build_document(list_entry: dict, detail: dict | None) -> dict:
    doc = dict(list_entry)
    doc.pop("url_path", None)
    doc["id"] = f"{list_entry['gp_code']}_{list_entry['ityp']}_{list_entry['inr']}"
    doc["url"] = f"https://www.parlament.gv.at{list_entry['url_path']}"

    detail_ok = detail is not None
    doc["detail_ok"] = detail_ok

    if detail_ok:
        parsed = parse_detail(detail)
        doc["description"] = parsed["description"]
        # The detail page's title/zitation are cleaner than the filter list's.
        doc["title"] = parsed["title"] or doc["title"]
        doc["zitation"] = parsed["zitation"] or doc["zitation"]
        doc["stages"] = parsed["stages"]
        doc["documents"] = parsed["documents"]
        doc["personen_namen"] = parsed["personen_namen"]
    else:
        doc["description"] = ""
        doc["stages"] = []
        doc["documents"] = []
        doc["personen_namen"] = []

    semantic_parts = [doc["title"], doc["description"]]
    doc["_semantic_text"] = ". ".join(p for p in semantic_parts if p)[:2000]

    doc["indexed_at"] = datetime.now(timezone.utc).isoformat()
    return doc
