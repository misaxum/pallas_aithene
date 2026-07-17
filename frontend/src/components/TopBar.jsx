import RefreshIcon from "@mui/icons-material/Refresh";
import AppBar from "@mui/material/AppBar";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import LinearProgress from "@mui/material/LinearProgress";
import Stack from "@mui/material/Stack";
import Toolbar from "@mui/material/Toolbar";
import Typography from "@mui/material/Typography";
import { PHASE_LABELS, overallFraction, progressSummary } from "../reindexProgress.js";

const STATUS_COLOR = {
  green: "#2E7D5B",
  yellow: "#B8860B",
  red: "#B3261E",
};

export default function TopBar({ health, reindexStatus, onOpenReindex }) {
  const running = !!reindexStatus?.running;

  const dotColor = STATUS_COLOR[health?.opensearch_status] || "#9AA5B1";

  const lastIndexed = health?.last_indexed_at
    ? new Date(health.last_indexed_at).toLocaleString("de-AT", { dateStyle: "medium", timeStyle: "short" })
    : "noch nie";

  const statusLine = health
    ? `${health.doc_count.toLocaleString("de-AT")} Dokumente · zuletzt indiziert ${lastIndexed}`
    : "lädt…";

  const fraction = running ? overallFraction(reindexStatus) : null;
  const percent = fraction != null ? Math.min(100, Math.round(fraction * 100)) : null;

  return (
    <AppBar position="static" color="default" elevation={0} sx={{ borderBottom: "1px solid", borderColor: "divider" }}>
      <Toolbar sx={{ gap: 2, flexWrap: "wrap", py: 1.5, px: "32px !important" }}>
        <Box sx={{ display: "flex", alignItems: "center", gap: 1.5, mr: 2 }}>
          <Box
            sx={{
              bgcolor: "primary.main",
              color: "primary.contrastText",
              fontWeight: 700,
              fontSize: 12.5,
              letterSpacing: "0.02em",
              width: 30,
              height: 30,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              borderRadius: 1.5,
            }}
          >
            AT
          </Box>
          <Typography variant="h6" component="div" lineHeight={1.1}>
            Parlament Gegenstände
          </Typography>
        </Box>

        <Stack
          direction="row"
          spacing={0.75}
          alignItems="center"
          sx={{ flexGrow: 1, color: "text.secondary", fontSize: 13.5 }}
        >
          <Box
            component="span"
            sx={{ width: 8, height: 8, borderRadius: "50%", bgcolor: dotColor, flexShrink: 0 }}
            title={`OpenSearch: ${health?.opensearch_status ?? "unbekannt"}`}
          />
          <Typography variant="body2" color="text.secondary" noWrap>
            {statusLine}
          </Typography>
        </Stack>

        <Button variant="contained" startIcon={<RefreshIcon />} onClick={onOpenReindex} disabled={running}>
          {running ? "Läuft…" : "Neu indizieren"}
        </Button>
      </Toolbar>

      {running && (
        <Box sx={{ px: 3, pb: 1 }}>
          <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 0.5 }}>
            <Typography variant="caption" fontWeight={600} color="text.secondary">
              {PHASE_LABELS[reindexStatus.phase] || reindexStatus.phase} — {progressSummary(reindexStatus)}
            </Typography>
            <Typography
              variant="caption"
              color="primary"
              sx={{ cursor: "pointer", fontWeight: 600 }}
              onClick={onOpenReindex}
            >
              {percent != null ? `${percent}%` : ""} Details
            </Typography>
          </Stack>
          <LinearProgress variant={percent != null ? "determinate" : "indeterminate"} value={percent ?? 0} />
        </Box>
      )}
    </AppBar>
  );
}
