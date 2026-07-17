export const PHASE_LABELS = {
  idle: "Bereit",
  listing: "Liste wird geladen…",
  details: "Detailseiten werden abgerufen…",
  indexing: "Wird eingebettet & indiziert…",
  done: "Abgeschlossen",
  error: "Fehler",
};

export function overallFraction(status) {
  const total = status?.total_known;
  if (!total) return null;
  if (status.phase === "listing") return 0;
  if (status.phase === "details") return (status.details_done ?? 0) / (2 * total);
  if (status.phase === "indexing" || status.phase === "done") {
    return (total + (status.index_done ?? 0)) / (2 * total);
  }
  return null;
}

export function progressSummary(status) {
  if (!status) return "";
  const parts = [];
  parts.push(`Liste: ${status.list_collected}${status.total_known ? ` / ${status.total_known}` : ""}`);
  if (status.details_total != null) parts.push(`Details: ${status.details_done} / ${status.details_total}`);
  if (status.index_total != null) parts.push(`Indiziert: ${status.index_done} / ${status.index_total}`);
  return parts.join(" · ");
}
