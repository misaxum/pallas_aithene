import Box from "@mui/material/Box";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Chip from "@mui/material/Chip";
import Link from "@mui/material/Link";
import Pagination from "@mui/material/Pagination";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";

function formatDate(iso) {
  if (!iso) return null;
  try {
    return new Date(iso).toLocaleDateString("de-AT");
  } catch {
    return iso;
  }
}

export default function ResultsList({ data, loading, error, page, onPageChange }) {
  if (error) {
    return (
      <Box sx={{ p: 4, textAlign: "center", border: "1px dashed", borderColor: "error.main", borderRadius: 2 }}>
        <Typography color="error">Fehler bei der Suche: {error}</Typography>
      </Box>
    );
  }

  if (!data) {
    return null;
  }

  if (data.hits.length === 0) {
    return (
      <Box sx={{ p: 6, textAlign: "center", border: "1px dashed", borderColor: "divider", borderRadius: 2 }}>
        <Typography color="text.secondary">Keine Treffer für diese Suche/Filterkombination.</Typography>
      </Box>
    );
  }

  const totalPages = Math.max(1, Math.ceil(data.total / data.pagesize));

  return (
    <Box>
      <Typography variant="caption" color="text.secondary" sx={{ mb: 2, display: "block" }}>
        {data.total.toLocaleString("de-AT")} Treffer · {data.took_ms} ms · Seite {data.page} von {totalPages}
        {loading && " · aktualisiere…"}
      </Typography>

      <Stack spacing={1.25}>
        {data.hits.map((hit) => (
          <Card
            key={hit.id}
            variant="outlined"
            sx={{
              "&:hover": { borderColor: "#C7CFD8", bgcolor: "#FBFCFD" },
            }}
          >
            <CardContent sx={{ py: 2, "&:last-child": { pb: 2 } }}>
              <Typography variant="subtitle1" component="div" sx={{ mb: 1, lineHeight: 1.4 }}>
                <Link href={hit.url} target="_blank" rel="noopener" underline="hover" color="text.primary" fontWeight={600}>
                  {hit.title}
                </Link>
                {hit.zitation && (
                  <Typography component="span" variant="body2" color="text.secondary" sx={{ ml: 0.75 }}>
                    {hit.zitation}
                  </Typography>
                )}
              </Typography>
              <Stack direction="row" spacing={0.75} flexWrap="wrap" useFlexGap sx={{ mb: 1.25 }}>
                {(hit.fraktionen || []).map((f) => (
                  <Chip
                    key={f}
                    size="small"
                    label={f}
                    sx={{ bgcolor: "#EAF0F6", color: "primary.main", fontWeight: 600 }}
                  />
                ))}
                {hit.art && <Chip size="small" label={hit.art} sx={{ bgcolor: "#F0F2F4", color: "text.secondary" }} />}
                {hit.status_code && (
                  <Chip size="small" label={`Status ${hit.status_code}`} sx={{ bgcolor: "#F0F2F4", color: "text.secondary" }} />
                )}
                {formatDate(hit.datum) && (
                  <Chip size="small" label={formatDate(hit.datum)} sx={{ bgcolor: "#F0F2F4", color: "text.secondary" }} />
                )}
              </Stack>
              <Typography
                variant="body2"
                color="text.secondary"
                sx={{ "& mark": { bgcolor: "#DCE6F0", color: "primary.dark", px: 0.3, borderRadius: 0.5, fontWeight: 600 } }}
                dangerouslySetInnerHTML={{
                  __html: hit.snippet || (hit.description || "").slice(0, 220),
                }}
              />
            </CardContent>
          </Card>
        ))}
      </Stack>

      <Stack alignItems="center" sx={{ mt: 4 }}>
        <Pagination
          count={totalPages}
          page={page}
          onChange={(_, p) => onPageChange(p)}
          color="primary"
          shape="rounded"
        />
      </Stack>
    </Box>
  );
}
