import { useEffect, useRef, useState } from "react";
import SmartToyIcon from "@mui/icons-material/SmartToy";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Chip from "@mui/material/Chip";
import CircularProgress from "@mui/material/CircularProgress";
import Link from "@mui/material/Link";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";

function formatDate(iso) {
  if (!iso) return null;
  try {
    return new Date(iso).toLocaleDateString("de-AT");
  } catch {
    return null;
  }
}

// Reads the /api/rag/ask NDJSON stream directly (fetch + ReadableStream)
// rather than waiting for the full answer — a small local model still takes
// a few seconds to generate, and streaming tokens in as they arrive makes
// that feel responsive instead of like a stalled request.
export default function RagAnswer({ query, filters, dateFrom, dateTo }) {
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState([]);
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState(null);
  const abortRef = useRef(null);

  useEffect(() => {
    const q = query.trim();
    abortRef.current?.abort();
    setAnswer("");
    setSources([]);
    setError(null);

    if (!q) {
      return undefined;
    }

    const controller = new AbortController();
    abortRef.current = controller;
    setStreaming(true);

    (async () => {
      try {
        const resp = await fetch("/api/rag/ask", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({
            mode: "hybrid",
            query: q,
            filters,
            date_from: dateFrom || null,
            date_to: dateTo || null,
            page: 1,
            pagesize: 20,
          }),
          signal: controller.signal,
        });
        if (!resp.ok || !resp.body) {
          throw new Error(`HTTP ${resp.status}`);
        }

        const reader = resp.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop();
          for (const line of lines) {
            if (!line.trim()) continue;
            const msg = JSON.parse(line);
            if (msg.type === "sources") setSources(msg.sources);
            else if (msg.type === "token") setAnswer((a) => a + msg.text);
            else if (msg.type === "error") setError(msg.message);
          }
        }
      } catch (err) {
        if (err.name !== "AbortError") setError(err.message);
      } finally {
        setStreaming(false);
      }
    })();

    return () => controller.abort();
  }, [query, filters, dateFrom, dateTo]);

  if (!query.trim()) {
    return (
      <Box sx={{ p: 6, textAlign: "center", border: "1px dashed", borderColor: "divider", borderRadius: 2 }}>
        <SmartToyIcon sx={{ color: "text.secondary", opacity: 0.4, fontSize: 28, mb: 1 }} />
        <Typography color="text.secondary">
          Stelle eine Frage zum Datensatz — z. B. „Welche Anfragen gibt es zum Thema Pflegepersonal?“
        </Typography>
      </Box>
    );
  }

  return (
    <Stack spacing={2}>
      <Card variant="outlined">
        <CardContent sx={{ py: 2.5 }}>
          <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 1.75 }}>
            <SmartToyIcon color="primary" fontSize="small" />
            <Typography variant="subtitle2" fontWeight={700}>
              Materialien-Assistent
            </Typography>
            {streaming && <CircularProgress size={14} thickness={5} />}
          </Stack>
          {error ? (
            <Alert severity="error">{error}</Alert>
          ) : (
            <Typography variant="body1" sx={{ whiteSpace: "pre-wrap" }}>
              {answer || (streaming ? "…" : "")}
            </Typography>
          )}
        </CardContent>
      </Card>

      {sources.length > 0 && (
        <Box>
          <Typography variant="overline" color="text.secondary">
            Quellen
          </Typography>
          <Stack spacing={1} sx={{ mt: 1 }}>
            {sources.map((s) => (
              <Card key={s.id} variant="outlined">
                <CardContent sx={{ py: 1.25, "&:last-child": { pb: 1.25 } }}>
                  <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
                    <Link href={s.url} target="_blank" rel="noopener" underline="hover" color="text.primary" fontWeight={600}>
                      {s.title}
                    </Link>
                    {s.zitation && (
                      <Typography variant="body2" color="text.secondary">
                        {s.zitation}
                      </Typography>
                    )}
                    {s.art && <Chip size="small" label={s.art} sx={{ bgcolor: "#F0F2F4", color: "text.secondary" }} />}
                    {formatDate(s.datum) && (
                      <Chip size="small" label={formatDate(s.datum)} sx={{ bgcolor: "#F0F2F4", color: "text.secondary" }} />
                    )}
                  </Stack>
                </CardContent>
              </Card>
            ))}
          </Stack>
        </Box>
      )}
    </Stack>
  );
}
