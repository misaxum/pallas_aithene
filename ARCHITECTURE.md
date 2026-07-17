# Architektur

Kurzüberblick, wie Daten von parlament.gv.at bis zur Suche/RAG-Antwort im Browser fließen.

```mermaid
flowchart TB
    PV["parlament.gv.at<br/>Filter-API (showAll=true, 1 Request)<br/>+ Detail-JSON je Gegenstand"]

    subgraph indexer["Indexer — backend/app/indexing/"]
        FETCH["fetch.py<br/>httpx AsyncClient, rate-limited"]
        PARSE["parse.py<br/>~36 Header-Attribute + Detail-Felder<br/>→ ein Dokument-Schema"]
        EMBED["embeddings.py<br/>sentence-transformers<br/>multilingual MiniLM, 384-dim"]
        BULK["indexer.py<br/>Bulk-Index, Progress-Tracking"]
    end

    subgraph os["OpenSearch — Suchindex + Vektordatenbank"]
        IDX[("Index „gegenstaende“<br/>keyword / text / nested / knn_vector")]
    end

    subgraph backend["FastAPI — backend/app/"]
        SEARCH["search_service.py<br/>Volltext (BM25) · Semantisch (kNN)<br/>Hybrid (RRF) · Metadaten"]
        FACETS["facets.py<br/>dynamische Facetten-Discovery"]
        RAG["rag.py<br/>Retrieval + Prompt + Streaming"]
    end

    subgraph llm["Ollama — lokales LLM"]
        MODEL["qwen2.5:3b/1.5b-instruct<br/>Temperatur 0.1"]
    end

    subgraph fe["Frontend — React + MUI"]
        UI["SearchBar · FacetFilterBar<br/>ResultsList · RagAnswer"]
    end

    PV --> FETCH --> PARSE --> EMBED --> BULK --> IDX

    UI <-->|"REST"| SEARCH
    UI <-->|"REST"| FACETS
    UI <-->|"NDJSON-Stream"| RAG

    SEARCH <--> IDX
    FACETS <--> IDX
    RAG -->|"1 Retrieval: hybrid_search()"| IDX
    RAG -->|"2 Prompt + Quellen"| MODEL
    MODEL -->|"3 Token-Stream"| RAG

    EMBED -.->|"gleiches Modell, Query-Vektor"| SEARCH
```

## 1. Datenquelle & Indizierungs-Pipeline (`backend/app/indexing/`)

- **Listen-Fetch** (`fetch.py`): ein einziger `POST …/Filter/api/filter/data/101?showAll=true` liefert alle passenden Zeilen (~22.500) in einem Request statt Pagination.
- **Detail-Fetch**: pro Gegenstand ein `GET …/gegenstand/{GP}/{ITYP}/{INR}?json=true` — begrenzte Nebenläufigkeit + Verzögerung (rücksichtsvoll gegenüber dem öffentlichen Server).
- **Parsing** (`parse.py`): Header-Spalten werden dynamisch über `feld_name` gemappt (nicht per fixem Index), liefert nahezu alle 36 Filter-Attribute (Art, Status, Fraktion, Themen, Schlagworte, Abstimmung, VHG, …) plus Detail-Felder (Beschreibung, Verlauf/Stages, Dokumente, beteiligte Personen).
- **Keine PDF-Textextraktion**: bewusst nur strukturierte JSON-Felder — viele Anhänge sind gescannte Bilder ohne Text-Layer, OCR wäre ein eigenes Projekt.
- **Embedding** (`embeddings.py`): `sentence-transformers` (`paraphrase-multilingual-MiniLM-L12-v2`, 384 Dimensionen) kodiert Titel+Beschreibung zu einem Vektor. Modell wird beim Docker-Build ins Image gebacken (kein Download zur Laufzeit).
- **Bulk-Index** (`indexer.py`): `opensearch-py` `helpers.bulk`, batchweise, idempotent über `_id = GP_ITYP_INR`; Fortschritt in `progress.py` (In-Memory) für die Live-Anzeige im Frontend.

## 2. OpenSearch — Suchindex & Vektordatenbank

Ein Index (`gegenstaende`), ein Schema für alles:

- **keyword**-Felder → Facetten (dynamisch aus dem Mapping erkannt, `facets.py`, Blockliste für IDs/hochkardinale Felder)
- **text**-Felder (deutscher Analyzer) → Volltextsuche/BM25
- **nested**-Felder (`stages`, `documents`) → Verlauf/Dokumente
- **knn_vector** (`embedding`, HNSW/Lucene-Engine, Cosine) → semantische Suche

Facetten-Zählungen laufen über eine `global`-Aggregation, damit jede Facette ihren eigenen Filter ausschließen kann — nur so bleiben die Werte einer gerade gewählten Facette stabil, während alle anderen sich korrekt einschränken.

## 3. Backend/API (FastAPI, `search_service.py`)

| Modus | Mechanik |
|---|---|
| Volltext | `multi_match` (BM25) + Highlighting |
| Semantisch | Query → Embedding (gleiches Modell wie Indexierung) → kNN-Suche |
| Hybrid | BM25-Treffer + kNN-Treffer, gemergt per **Reciprocal Rank Fusion** in Python (kein Search-Pipeline-Feature nötig) |
| Metadaten | gefilterte Liste + vollständige Facetten |
| Suggest | `match_bool_prefix` für Titel-Autocomplete; Attribut-Vorschläge rein clientseitig aus bereits geladenen Facetten |

## 4. RAG-Modus — „Materialien-Assistent" (`rag.py` + Ollama)

1. **Retrieval**: ruft intern dieselbe `hybrid_search()` auf — kein separater Retrieval-Code zum Pflegen.
2. **Prompt**: System-Prompt zwingt das Modell, nur anhand der gelieferten Quellen zu antworten, Zitations-Referenzen zu nennen und bei fehlender Information das zu sagen statt zu spekulieren.
3. **Generation**: **Ollama** (eigener Docker-Service) mit einem kleinen Instruct-Modell (Standard `qwen2.5:3b-instruct`, per `RAG_MODEL` austauschbar), Temperatur 0.1 — Korrektheit/Kürze statt Kreativität.
4. **Streaming**: NDJSON-Stream (`sources` → `token`* → `done`/`error`) vom Backend zum Frontend, damit die Antwort trotz CPU-Inferenz responsiv wirkt.

## 5. Frontend (React + MUI, `frontend/`)

Von Vite gebaut, als statische Dateien direkt von FastAPI ausgeliefert (ein Docker-Image, zwei Build-Stages: Node baut `dist/`, Python übernimmt es als `static/`).

- `TopBar` — Cluster-/Index-Status, Reindex-Trigger mit Live-Fortschritt
- `SearchBar` — Autocomplete (Titel-Treffer + Attribut-Filter-Vorschläge, visuell getrennt)
- `FacetFilterBar` — dynamische, kontextuelle Facetten
- `ResultsList` / `RagAnswer` — modusabhängiger Hauptinhalt

## 6. Orchestrierung (`docker-compose.yml`)

```
opensearch          offizielles Image, k-NN-Plugin bereits enthalten
ollama + ollama-init   lokales LLM-Serving + einmaliger Modell-Pull
backend             Dockerfile: Node-Stage baut Frontend → Python-Stage (FastAPI + static/)
```
