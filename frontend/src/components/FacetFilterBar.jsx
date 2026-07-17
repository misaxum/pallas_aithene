import { useMemo, useState } from "react";
import CloseIcon from "@mui/icons-material/Close";
import DateRangeIcon from "@mui/icons-material/DateRange";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Chip from "@mui/material/Chip";
import Popover from "@mui/material/Popover";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import FacetAutocomplete from "./FacetAutocomplete.jsx";
import MoreFiltersDialog from "./MoreFiltersDialog.jsx";

function DateRangeButton({ dateFrom, dateTo, onDateChange }) {
  const [anchorEl, setAnchorEl] = useState(null);
  const active = Boolean(dateFrom || dateTo);

  return (
    <>
      <Button
        variant={active ? "contained" : "outlined"}
        color={active ? "primary" : "inherit"}
        startIcon={<DateRangeIcon fontSize="small" />}
        endIcon={<ExpandMoreIcon fontSize="small" />}
        onClick={(e) => setAnchorEl(e.currentTarget)}
        sx={{ height: 38, fontSize: "0.85rem" }}
      >
        Zeitraum
      </Button>
      <Popover
        open={Boolean(anchorEl)}
        anchorEl={anchorEl}
        onClose={() => setAnchorEl(null)}
        anchorOrigin={{ vertical: "bottom", horizontal: "left" }}
      >
        <Stack direction="row" spacing={1} sx={{ p: 1.75 }}>
          <TextField
            type="date"
            size="small"
            label="Von"
            InputLabelProps={{ shrink: true }}
            value={dateFrom}
            onChange={(e) => onDateChange("from", e.target.value)}
          />
          <TextField
            type="date"
            size="small"
            label="Bis"
            InputLabelProps={{ shrink: true }}
            value={dateTo}
            onChange={(e) => onDateChange("to", e.target.value)}
          />
        </Stack>
      </Popover>
    </>
  );
}

export default function FacetFilterBar({
  facetGroups,
  fieldLabels,
  filters,
  onSetFacetValues,
  onRemoveFacetValue,
  dateFrom,
  dateTo,
  onDateChange,
  onClear,
  total,
  facetsComplete,
}) {
  const [moreOpen, setMoreOpen] = useState(false);

  const primaryGroups = useMemo(() => facetGroups.filter((g) => g.primary), [facetGroups]);
  const secondaryGroups = useMemo(() => facetGroups.filter((g) => !g.primary), [facetGroups]);

  const activeChips = useMemo(() => {
    const chips = [];
    for (const [field, values] of Object.entries(filters)) {
      for (const value of values || []) {
        chips.push({ field, value, label: fieldLabels[field] || field });
      }
    }
    return chips;
  }, [filters, fieldLabels]);

  const hasDateRange = Boolean(dateFrom || dateTo);
  const hasAnyFilter = activeChips.length > 0 || hasDateRange;
  const secondaryActiveCount = secondaryGroups.reduce((sum, g) => sum + (filters[g.field]?.length || 0), 0);

  return (
    <Box sx={{ px: 4, py: 2, bgcolor: "background.paper", borderBottom: "1px solid", borderColor: "divider" }}>
      <Stack direction="row" alignItems="baseline" justifyContent="space-between" sx={{ mb: 1.25 }}>
        <Typography variant="overline" color="text.secondary">
          Filter
        </Typography>
        <Typography variant="caption" color="text.secondary">
          {total?.toLocaleString("de-AT") ?? "…"} Gegenstände
          {facetsComplete === false && " · einzelne Filterlisten gekürzt"}
        </Typography>
      </Stack>

      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap alignItems="center">
        {primaryGroups.map((group) => (
          <FacetAutocomplete
            key={group.field}
            group={group}
            selected={filters[group.field] || []}
            onChange={(keys) => onSetFacetValues(group.field, keys)}
          />
        ))}
        <DateRangeButton dateFrom={dateFrom} dateTo={dateTo} onDateChange={onDateChange} />
        <Button
          variant={secondaryActiveCount > 0 ? "contained" : "outlined"}
          color={secondaryActiveCount > 0 ? "primary" : "inherit"}
          onClick={() => setMoreOpen(true)}
          sx={{ height: 38, fontSize: "0.85rem" }}
        >
          {secondaryActiveCount > 0 ? `Weitere Filter (${secondaryActiveCount})` : "Weitere Filter"}
        </Button>
        {hasAnyFilter && (
          <Button color="inherit" onClick={onClear} sx={{ height: 38, fontSize: "0.85rem" }}>
            Zurücksetzen
          </Button>
        )}
      </Stack>

      {hasAnyFilter && (
        <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap sx={{ mt: 1.5 }}>
          {hasDateRange && (
            <Chip
              size="small"
              label={`Zeitraum: ${dateFrom || "…"} – ${dateTo || "…"}`}
              onDelete={() => {
                onDateChange("from", "");
                onDateChange("to", "");
              }}
              deleteIcon={<CloseIcon fontSize="small" />}
            />
          )}
          {activeChips.map((chip) => (
            <Chip
              key={`${chip.field}:${chip.value}`}
              size="small"
              label={`${chip.label}: ${chip.value || "(leer)"}`}
              onDelete={() => onRemoveFacetValue(chip.field, chip.value)}
              deleteIcon={<CloseIcon fontSize="small" />}
            />
          ))}
        </Stack>
      )}

      <MoreFiltersDialog
        open={moreOpen}
        onClose={() => setMoreOpen(false)}
        groups={secondaryGroups}
        filters={filters}
        onSetFacetValues={onSetFacetValues}
      />
    </Box>
  );
}
