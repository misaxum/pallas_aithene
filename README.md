# Parlament Gegenstände Suche

Indiziert Gegenstände (Anfragen, Berichte, Gesetzesvorschläge, …) von
[parlament.gv.at](https://www.parlament.gv.at) in OpenSearch und bietet eine
Web-UI mit fünf Modi:

- **Volltext** – klassische BM25-Suche über Titel/Beschreibung/Verlauf (deutscher Analyzer, Highlighting)
- **Semantisch** – k-NN-Vektorsuche auf Basis eines lokalen, multilingualen Embedding-Modells
- **Hybrid** – Volltext + Semantik kombiniert per Reciprocal Rank Fusion
- **Metadaten** – Facettierte Filterung mit vollständigen, exakten Trefferzahlen (keine Kürzung)
- **KI-Antwort** – Frage-Antwort über den Datensatz per lokalem, kleinem Sprachmodell (Ollama), gegründet auf per Hybrid-Suche abgerufenen Quellen

Die Web-UI (React + Material UI) zeigt außerdem Index-Status (Dokumentanzahl,
Cluster-Health, Zeitpunkt der letzten Indizierung), erlaubt das Anstoßen eines
Reindex-Laufs per Knopfdruck mit Live-Fortschrittsanzeige, und bietet ein
Autocomplete-Suchfeld mit zwei visuell getrennten Vorschlagsarten: Titel-Treffer
und direkt anwendbare Attribut-Filter (z. B. „Fraktion: FPÖ“). Alle Facetten
(auch mit hunderten Werten) werden per virtualisiertem MUI-Autocomplete
dargestellt, ohne Werte abzuschneiden.

## Architektur

```
docker-compose.yml (build context: Repo-Root)
├── opensearch        offizielles Image, k-NN-Plugin bereits enthalten
├── ollama             lokales LLM-Serving, + ollama-init (einmaliger Modell-Pull)
└── backend           Dockerfile mit zwei Stages:
    │                   1) node: baut frontend/ (Vite + React + MUI) → dist/
    │                   2) python: FastAPI, übernimmt dist/ als static/
    ├── app/search_service.py    Such-Logik (4 Suchmodi) + dynamische Facetten
    ├── app/rag.py               Retrieval (Hybrid-Suche) + Prompt + Ollama-Streaming
    ├── app/facets.py            Facettenfelder dynamisch aus dem Mapping abgeleitet
    ├── app/indexing/            Scraper (showAll=true, ein Request) + Parser + Embedding + Bulk-Index
    │   └── progress.py          In-Memory-Fortschrittsstatus für /api/admin/reindex/status
    └── frontend/                React + MUI: TopBar, SearchBar (Autocomplete), FacetFilterBar, ResultsList, RagAnswer
```

Es gibt bewusst keinen separaten Indexer-Service: Der Indexer läuft entweder
als CLI-Befehl im Backend-Image (`docker compose run`) oder wird über
`POST /api/admin/reindex` aus der UI heraus als Hintergrund-Thread im
laufenden Backend-Prozess gestartet (eigener Event-Loop, damit Embedding/Bulk-
Index den API-Server nicht blockiert). Fortschritt wird in einem simplen
In-Memory-Status gehalten (`app/indexing/progress.py`) und über
`GET /api/admin/reindex/status` gepollt — ausreichend für einen Single-Worker-
Prozess, keine Datenbank o.ä. nötig.

**Hinweis für eigene Rebuilds:** `sentence-transformers` benötigt in Kombination
mit neueren `transformers`-Versionen das Paket `accelerate` (in
`requirements.txt` gepinnt), sonst schlägt das Laden des Modells zur Laufzeit
mit `Cannot copy out of meta tensor` fehl.

### Datenfluss

1. `POST /Filter/api/filter/data/101?showAll=true` liefert **alle** passenden
   Listen-Zeilen (Metadaten wie GP, Art, Status, Fraktion, Themen,
   Schlagworte, Datum, URL, Abstimmungsergebnis, …) in einem einzigen Request
   — kein Paging über hunderte Seiten nötig.
2. Für jeden Gegenstand wird zusätzlich `https://www.parlament.gv.at/gegenstand/{GP}/{ITYP}/{INR}?json=true`
   abgerufen (Beschreibung, Verlauf/Stages, Dokumente, beteiligte Personen).
3. Beide Quellen werden zu einem Dokument zusammengeführt (fast alle 36
   Header-Attribute der Filter-API landen als Feld im Dokument), ein Embedding
   aus Titel+Beschreibung berechnet und alles per Bulk-API in OpenSearch
   indiziert.

### Design-Entscheidungen (bewusst einfach gehalten)

- **Hybrid-Suche** wird per RRF in Python gemergt (statt OpenSearch-Search-Pipeline
  mit `normalization-processor`) — funktioniert versionsunabhängig und ist
  einfacher zu debuggen.
- **Embeddings** laufen lokal per `sentence-transformers`
  (`paraphrase-multilingual-MiniLM-L12-v2`, 384 Dimensionen) — kein API-Key,
  funktioniert offline, gutes Deutsch/Multilingual-Verständnis. Das Modell wird
  beim Docker-Build ins Image gebacken.
- **Volltextsuche** deckt nur strukturierte Textfelder ab (Titel, Beschreibung,
  Verlauf, Zitation, beteiligte Personen) — **keine** PDF-Volltextextraktion,
  da viele Dokumente gescannte Bilder ohne Text-Layer sind (OCR wäre ein
  eigenes Projekt).
- **Metadaten-Vollständigkeit**: Aggregationen laufen mit `track_total_hits: true`
  und `size: 2000` pro Facette; die API meldet `facets_complete: false`, falls
  eine Facette dennoch gekürzt wurde (statt das stillschweigend zu tun).
- **Rate-Limiting gegenüber parlament.gv.at**: Der Indexer holt Detailseiten
  mit begrenzter Nebenläufigkeit (`INDEX_CONCURRENCY`, Standard 5) und einer
  Verzögerung pro Request (`INDEX_DELAY_MS`, Standard 200ms) — bewusst
  rücksichtsvoll gegenüber einem öffentlichen Regierungsserver. Für GP XXVIII
  (~22.500 Einträge) dauert ein vollständiger Lauf damit ca. 30–40 Minuten
  (die Listen-Abfrage selbst ist dank `showAll=true` nur noch ein Request von
  wenigen Sekunden; die Detail-Abrufe sind der eigentliche Zeitfaktor).
- **Facetten sind dynamisch, nicht hardcodiert**: `app/facets.py` leitet die
  Facettenliste aus den tatsächlichen `keyword`-Feldern im Index-Mapping ab
  (minus einer kleinen Blockliste für IDs/hochkardinale Felder wie `zitation`).
  Neue indizierte Felder tauchen automatisch als Filter auf. Jede Facette wird
  mit einer eigenen `global`-Aggregation berechnet, die alle AUSSER ihrem
  eigenen Filter anwendet — so bleiben die Zahlen der gerade gewählten
  Facette stabil (volle Werte), während alle anderen Facetten sich korrekt
  auf die aktuelle Auswahl einschränken.
- **KI-Antwort-Modus (RAG)**: bewusst ein *kleines* lokales Modell
  (`RAG_MODEL`, Standard `qwen2.5:3b-instruct`) über Ollama statt einer
  externen API — kostenlos, offline, schnell auf CPU. Temperatur niedrig
  (0.1), da Korrektheit/Kürze wichtiger ist als Kreativität. Die Antwort wird
  ausschließlich auf Basis der per Hybrid-Suche abgerufenen Quellen generiert
  (Prompt weist das Modell explizit an, bei fehlender Information das zu
  sagen statt zu spekulieren) und gestreamt, damit sie trotz CPU-Inferenz
  responsiv wirkt.

## Start

```bash
docker compose up -d --build
```

Beim ersten Start lädt/baut das Backend-Image das Embedding-Modell (~500 MB),
das dauert etwas. Danach:

```bash
curl http://localhost:8000/api/health
```

## Indizieren

Der Indexer läuft als einmaliger Befehl im Backend-Image (Standard-Scope aus
`.env`, siehe `.env.example`):

```bash
# Erst mit kleinem Limit testen:
docker compose run --rm backend python -m app.indexing.cli --limit 200

# Danach vollständiger Lauf für GP XXVIII (~22.500 Items, ~30-40 Min):
docker compose run --rm backend python -m app.indexing.cli

# Index komplett neu aufbauen:
docker compose run --rm backend python -m app.indexing.cli --recreate-index

# Andere Gesetzgebungsperiode(n):
docker compose run --rm backend python -m app.indexing.cli --gp XXVII XXVIII
```

Der Lauf ist idempotent (Dokument-ID = `GP_ITYP_INR`), erneutes Ausführen
aktualisiert bestehende Einträge statt sie zu duplizieren. Items, für die der
Detail-Abruf dauerhaft fehlschlägt, werden trotzdem mit den Listen-Metadaten
indiziert; ihre IDs landen in `backend/logs/failed_items.json`.

## UI

Nach dem Indizieren: [http://localhost:8000](http://localhost:8000)

## Windows/Docker Desktop Hinweis

Falls der `opensearch`-Container mit einem `max virtual memory areas`-Fehler
abbricht, in der WSL2-Distribution von Docker Desktop einmalig ausführen:

```bash
wsl -d docker-desktop sysctl -w vm.max_map_count=262144
```

## API

- `GET /api/health` – Cluster-Status, Index vorhanden?, Dokumentanzahl
- `POST /api/facets` – `{ filters, date_from, date_to }` → kontextuelle, vollständige Facetten-Buckets + Gesamtanzahl
- `GET /api/suggest?q=...` – Titel-Vorschläge für das Autocomplete-Suchfeld
- `POST /api/search` – `{ mode, query, filters, date_from, date_to, page, pagesize }` (Modi: `fulltext`, `semantic`, `hybrid`, `metadata`)
- `POST /api/rag/ask` – `{ query, filters, date_from, date_to }` → NDJSON-Stream (`sources`, `token`, `done`/`error`)
- `POST /api/admin/reindex`, `GET /api/admin/reindex/status` – Reindex anstoßen/verfolgen

## Erster Start & Ressourcen

Der Ollama-Modell-Pull (`ollama-init`) lädt beim allerersten `docker compose up`
ein paar GB herunter — bis das fertig ist, liefert der KI-Antwort-Modus einen
Fehler statt einer Antwort. Fortschritt prüfen:

```bash
docker compose logs -f ollama-init
```
