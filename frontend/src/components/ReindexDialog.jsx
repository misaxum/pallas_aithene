import { useState } from "react";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Checkbox from "@mui/material/Checkbox";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import FormControlLabel from "@mui/material/FormControlLabel";
import LinearProgress from "@mui/material/LinearProgress";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { PHASE_LABELS, overallFraction } from "../reindexProgress.js";

export default function ReindexDialog({ open, onClose, status, onStart, starting }) {
  const [gpCodes, setGpCodes] = useState("XXVIII");
  const [allGps, setAllGps] = useState(false);
  const [limit, setLimit] = useState("0");
  const [recreate, setRecreate] = useState(false);

  const running = status?.running;
  const fraction = status ? overallFraction(status) : null;
  const percent = fraction != null ? Math.min(100, Math.round(fraction * 100)) : null;

  const handleStart = () => {
    onStart({
      all_gps: allGps,
      gp_codes: allGps
        ? []
        : gpCodes
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
      limit: parseInt(limit, 10) || 0,
      recreate_index: recreate,
    });
  };

  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>Neu indizieren</DialogTitle>
      <DialogContent>
        <Stack spacing={2.5} sx={{ mt: 0.5 }}>
          {!running && (
            <>
              <Typography variant="body2" color="text.secondary">
                Holt Gegenstände von parlament.gv.at (Filter-API + Detailseiten) und indiziert sie
                neu. Läuft mit rücksichtsvollem Rate-Limiting — ein voller Lauf für eine
                Gesetzgebungsperiode kann 30–40 Minuten dauern.
                {allGps && " Alle Gesetzgebungsperioden zusammen sind ein Vielfaches davon — entsprechend viel Zeit einplanen."}
              </Typography>
              <FormControlLabel
                control={<Checkbox checked={allGps} onChange={(e) => setAllGps(e.target.checked)} />}
                label="Alle Gesetzgebungsperioden indizieren (ignoriert das GP-Feld unten)"
              />
              <TextField
                label="Gesetzgebungsperiode(n) (GP_CODE)"
                helperText="Kommagetrennt, z. B. XXVII, XXVIII"
                value={gpCodes}
                onChange={(e) => setGpCodes(e.target.value)}
                disabled={allGps}
                fullWidth
                size="small"
              />
              <TextField
                label="Limit (0 = kein Limit)"
                type="number"
                value={limit}
                onChange={(e) => setLimit(e.target.value)}
                fullWidth
                size="small"
              />
              <FormControlLabel
                control={<Checkbox checked={recreate} onChange={(e) => setRecreate(e.target.checked)} />}
                label="Index vorher komplett neu aufbauen (löscht bestehende Daten)"
              />
            </>
          )}

          {status && status.phase !== "idle" && (
            <Box>
              <Stack direction="row" justifyContent="space-between" sx={{ mb: 0.5 }}>
                <Typography variant="body2" fontWeight={600}>
                  {PHASE_LABELS[status.phase] || status.phase}
                </Typography>
                {percent != null && (
                  <Typography variant="body2" color="text.secondary">
                    {percent}%
                  </Typography>
                )}
              </Stack>
              <LinearProgress
                variant={percent != null ? "determinate" : "indeterminate"}
                value={percent ?? 0}
              />
              <Stack spacing={0.5} sx={{ mt: 1.5 }}>
                <Typography variant="caption" color="text.secondary">
                  Liste: {status.list_collected}
                  {status.total_known ? ` / ${status.total_known}` : ""} Einträge gesammelt
                </Typography>
                {status.details_total != null && (
                  <Typography variant="caption" color="text.secondary">
                    Details: {status.details_done} / {status.details_total}
                  </Typography>
                )}
                {status.index_total != null && (
                  <Typography variant="caption" color="text.secondary">
                    Indiziert: {status.index_done} / {status.index_total}
                  </Typography>
                )}
              </Stack>
            </Box>
          )}

          {status?.phase === "done" && status.last_stats && (
            <Alert severity="success">
              Fertig: {status.last_stats.indexed} indiziert, {status.last_stats.detail_failed}{" "}
              ohne Detaildaten, in {status.last_stats.elapsed_seconds}s.
            </Alert>
          )}
          {status?.phase === "error" && (
            <Alert severity="error">Fehlgeschlagen: {status.error}</Alert>
          )}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{running ? "Im Hintergrund weiterlaufen lassen" : "Schließen"}</Button>
        {!running && (
          <Button variant="contained" onClick={handleStart} disabled={starting}>
            Indizierung starten
          </Button>
        )}
      </DialogActions>
    </Dialog>
  );
}
