import Box from "@mui/material/Box";
import { useCallback, useEffect, useRef, useState } from "react";
import * as api from "./api.js";
import FacetFilterBar from "./components/FacetFilterBar.jsx";
import RagAnswer from "./components/RagAnswer.jsx";
import ReindexDialog from "./components/ReindexDialog.jsx";
import ResultsList from "./components/ResultsList.jsx";
import SearchBar from "./components/SearchBar.jsx";
import TopBar from "./components/TopBar.jsx";

function isAbortError(err) {
  return err?.name === "AbortError";
}

export default function App() {
  const [mode, setMode] = useState("fulltext");
  const [queryInput, setQueryInput] = useState("");
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState({});
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [page, setPage] = useState(1);
  const pagesize = 20;

  const [facetsData, setFacetsData] = useState(null);
  const [fieldLabels, setFieldLabels] = useState({});
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [suggestions, setSuggestions] = useState([]);

  const [health, setHealth] = useState(null);
  const [reindexOpen, setReindexOpen] = useState(false);
  const [reindexStatus, setReindexStatus] = useState(null);
  const [reindexStarting, setReindexStarting] = useState(false);

  const pollTimer = useRef(null);
  const searchAbort = useRef(null);
  const facetsAbort = useRef(null);
  const suggestAbort = useRef(null);
  const suggestDebounce = useRef(null);

  const refreshHealth = useCallback(() => {
    api.getHealth().then(setHealth).catch(() => {});
  }, []);

  // Facets are computed contextually from the currently active filters (each
  // field's own counts exclude its own filter but include every other one),
  // independent of the free-text query/mode — so they refresh whenever a
  // filter or the date range changes, not on every keystroke.
  const refreshFacets = useCallback(() => {
    facetsAbort.current?.abort();
    const controller = new AbortController();
    facetsAbort.current = controller;
    api
      .getFacets({ filters, date_from: dateFrom || null, date_to: dateTo || null }, controller.signal)
      .then((data) => {
        setFacetsData(data);
        setFieldLabels((prev) => {
          const next = { ...prev };
          for (const g of data.facets) next[g.field] = g.label;
          return next;
        });
      })
      .catch((err) => {
        if (!isAbortError(err)) console.error(err);
      });
  }, [filters, dateFrom, dateTo]);

  const runSearch = useCallback(() => {
    // RAG mode does its own retrieval (see RagAnswer) and doesn't need a
    // separate results list — skip the redundant /api/search call.
    if (mode === "rag") return;
    searchAbort.current?.abort();
    const controller = new AbortController();
    searchAbort.current = controller;
    setLoading(true);
    setError(null);
    api
      .search(
        { mode, query, filters, date_from: dateFrom || null, date_to: dateTo || null, page, pagesize },
        controller.signal
      )
      .then((data) => {
        setResults(data);
        setLoading(false);
      })
      .catch((err) => {
        if (isAbortError(err)) return;
        setError(err.message);
        setLoading(false);
      });
  }, [mode, query, filters, dateFrom, dateTo, page]);

  useEffect(() => {
    refreshHealth();
  }, [refreshHealth]);

  useEffect(() => {
    refreshFacets();
  }, [refreshFacets]);

  useEffect(() => {
    runSearch();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode, query, filters, dateFrom, dateTo, page]);

  // Autocomplete suggestions combine two sources: title/text matches from
  // the backend (debounced, since it's a network round-trip) and attribute
  // matches computed instantly client-side from the facet buckets we already
  // hold in full (no truncation) — so typing "FPÖ" can suggest "Fraktion:
  // FPÖ" as a one-click filter without any extra request.
  useEffect(() => {
    clearTimeout(suggestDebounce.current);
    const text = queryInput.trim();
    if (!text) {
      setSuggestions([]);
      return undefined;
    }

    suggestDebounce.current = setTimeout(() => {
      suggestAbort.current?.abort();
      const controller = new AbortController();
      suggestAbort.current = controller;

      const lower = text.toLowerCase();
      const attributeMatches = [];
      for (const group of facetsData?.facets || []) {
        for (const b of group.buckets) {
          if ((b.key || "").toLowerCase().includes(lower)) {
            attributeMatches.push({
              type: "attribute",
              field: group.field,
              label: group.label,
              value: b.key,
              doc_count: b.doc_count,
            });
          }
        }
      }
      attributeMatches.sort((a, b) => b.doc_count - a.doc_count);
      const topAttributes = attributeMatches.slice(0, 6);

      api
        .suggestText(text, controller.signal)
        .then((data) => {
          const textSuggestions = data.items.map((it) => ({ type: "text", ...it }));
          setSuggestions([...textSuggestions, ...topAttributes]);
        })
        .catch((err) => {
          if (!isAbortError(err)) setSuggestions(topAttributes);
        });
    }, 200);

    return () => clearTimeout(suggestDebounce.current);
  }, [queryInput, facetsData]);

  // Poll reindex status; fast while running, slow otherwise, so the top bar
  // and dialog stay in sync even if triggered from another client (e.g. the CLI).
  useEffect(() => {
    let cancelled = false;

    const poll = () => {
      api
        .getReindexStatus()
        .then((status) => {
          if (cancelled) return;
          setReindexStatus((prev) => {
            if (prev?.running && !status.running) {
              refreshHealth();
              refreshFacets();
            }
            return status;
          });
          pollTimer.current = setTimeout(poll, status.running ? 1500 : 8000);
        })
        .catch(() => {
          pollTimer.current = setTimeout(poll, 8000);
        });
    };

    poll();
    return () => {
      cancelled = true;
      clearTimeout(pollTimer.current);
    };
  }, [refreshHealth, refreshFacets]);

  const handleSetFacetValues = (field, keys) => {
    setFilters((prev) => {
      const next = { ...prev };
      if (keys.length === 0) delete next[field];
      else next[field] = keys;
      return next;
    });
    setPage(1);
  };

  const handleRemoveFacetValue = (field, key) => {
    setFilters((prev) => {
      const next = { ...prev };
      const remaining = (prev[field] || []).filter((k) => k !== key);
      if (remaining.length === 0) delete next[field];
      else next[field] = remaining;
      return next;
    });
    setPage(1);
  };

  const handleClearFilters = () => {
    setFilters({});
    setDateFrom("");
    setDateTo("");
    setPage(1);
  };

  const handleModeChange = (m) => {
    setMode(m);
    setPage(1);
  };

  const handleSubmitQuery = (text) => {
    const value = (text ?? queryInput).trim();
    setQueryInput(value);
    setQuery(value);
    setSuggestions([]);
    setPage(1);
  };

  const handleSelectAttributeSuggestion = (field, value) => {
    setFilters((prev) => {
      const current = new Set(prev[field] || []);
      current.add(value);
      return { ...prev, [field]: Array.from(current) };
    });
    setQueryInput("");
    setSuggestions([]);
    setPage(1);
  };

  const handleStartReindex = (options) => {
    setReindexStarting(true);
    api
      .triggerReindex(options)
      .then(() => api.getReindexStatus())
      .then(setReindexStatus)
      .catch((err) => alert(`Indizierung konnte nicht gestartet werden: ${err.message}`))
      .finally(() => setReindexStarting(false));
  };

  return (
    <Box sx={{ minHeight: "100vh", bgcolor: "background.default" }}>
      <TopBar health={health} reindexStatus={reindexStatus} onOpenReindex={() => setReindexOpen(true)} />
      <SearchBar
        query={queryInput}
        onQueryChange={setQueryInput}
        onSubmit={handleSubmitQuery}
        mode={mode}
        onModeChange={handleModeChange}
        suggestions={suggestions}
        onSelectTextSuggestion={handleSubmitQuery}
        onSelectAttributeSuggestion={handleSelectAttributeSuggestion}
      />

      <FacetFilterBar
        facetGroups={facetsData?.facets || []}
        fieldLabels={fieldLabels}
        filters={filters}
        onSetFacetValues={handleSetFacetValues}
        onRemoveFacetValue={handleRemoveFacetValue}
        dateFrom={dateFrom}
        dateTo={dateTo}
        onDateChange={(which, value) => {
          if (which === "from") setDateFrom(value);
          else setDateTo(value);
          setPage(1);
        }}
        onClear={handleClearFilters}
        total={facetsData?.total}
        facetsComplete={facetsData?.facets_complete}
      />

      <Box sx={{ px: 4, py: 3.5, maxWidth: 1180 }}>
        {mode === "rag" ? (
          <RagAnswer query={query} filters={filters} dateFrom={dateFrom} dateTo={dateTo} />
        ) : (
          <ResultsList data={results} loading={loading} error={error} page={page} onPageChange={setPage} />
        )}
      </Box>

      <ReindexDialog
        open={reindexOpen}
        onClose={() => setReindexOpen(false)}
        status={reindexStatus}
        starting={reindexStarting}
        onStart={handleStartReindex}
      />
    </Box>
  );
}
