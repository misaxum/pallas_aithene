import json
import logging

import httpx

from .config import settings
from .schemas import SearchRequest
from .search_service import hybrid_search

log = logging.getLogger("app.rag")

SYSTEM_PROMPT = (
    "Du bist ein Assistent für die Recherche in parlamentarischen Dokumenten des österreichischen "
    "Nationalrats/Bundesrats. Beantworte die Frage NUR anhand der folgenden Quellen. Wenn die Antwort "
    "dort nicht enthalten ist, sage das ausdrücklich, statt zu spekulieren oder zu erfinden. Antworte "
    "kurz, präzise und sachlich auf Deutsch. Referenziere verwendete Quellen mit ihrer Zitation in "
    "eckigen Klammern, z. B. [6612/J]."
)


def _build_context(hits) -> str:
    parts = []
    for h in hits:
        snippet = (h.description or "")[: settings.rag_snippet_chars]
        parts.append(f"[{h.zitation or h.id}] {h.title}\nArt: {h.art} | Datum: {h.datum}\n{snippet}")
    return "\n\n".join(parts) if parts else "(keine passenden Dokumente gefunden)"


def retrieve(query: str, filters: dict | None, date_from: str | None, date_to: str | None):
    """Reuses the existing hybrid-search retrieval (BM25 + kNN via RRF) to
    ground the model — no separate retrieval logic to keep in sync."""
    req = SearchRequest(
        mode="hybrid",
        query=query,
        filters=filters or {},
        date_from=date_from,
        date_to=date_to,
        page=1,
        pagesize=settings.rag_context_docs,
    )
    return hybrid_search(req).hits


async def stream_answer(query: str, filters: dict | None, date_from: str | None, date_to: str | None):
    query = (query or "").strip()
    if not query:
        yield json.dumps({"type": "error", "message": "Keine Frage angegeben."}) + "\n"
        return

    hits = retrieve(query, filters, date_from, date_to)
    context = _build_context(hits)

    yield json.dumps(
        {
            "type": "sources",
            "sources": [
                {"id": h.id, "title": h.title, "url": h.url, "art": h.art, "zitation": h.zitation, "datum": h.datum}
                for h in hits
            ],
        }
    ) + "\n"

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Quellen:\n{context}\n\nFrage: {query}"},
    ]
    body = {
        "model": settings.rag_model,
        "messages": messages,
        "stream": True,
        # Low temperature on purpose: grounded, repeatable answers matter
        # here far more than creative variety.
        "options": {
            "temperature": 0.1,
            "num_predict": settings.rag_max_tokens,
            "num_ctx": settings.rag_num_ctx,
        },
    }
    url = f"http://{settings.ollama_host}:{settings.ollama_port}/api/chat"

    try:
        async with httpx.AsyncClient(timeout=settings.rag_timeout_s) as client:
            async with client.stream("POST", url, json=body) as resp:
                if resp.status_code != 200:
                    text = await resp.aread()
                    log.error("ollama chat failed (%s): %s", resp.status_code, text[:300])
                    yield json.dumps(
                        {
                            "type": "error",
                            "message": (
                                f"Lokales Sprachmodell ({settings.rag_model}) antwortete mit Fehler "
                                f"{resp.status_code}. Läuft der Modell-Download (ollama-init) noch?"
                            ),
                        }
                    ) + "\n"
                    return
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    data = json.loads(line)
                    content = data.get("message", {}).get("content")
                    if content:
                        yield json.dumps({"type": "token", "text": content}) + "\n"
                    if data.get("done"):
                        yield json.dumps({"type": "done"}) + "\n"
    except httpx.HTTPError as exc:
        log.exception("could not reach ollama")
        yield json.dumps(
            {"type": "error", "message": f"Lokales Sprachmodell nicht erreichbar: {exc}"}
        ) + "\n"
