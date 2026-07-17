import { useMemo } from "react";
import Autocomplete from "@mui/material/Autocomplete";
import Checkbox from "@mui/material/Checkbox";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import VirtualizedListbox from "./VirtualizedListbox.jsx";

// A single facet as a searchable, virtualized multi-select. Replaces the
// earlier hand-rolled Popover + plain checkbox list: MUI's Autocomplete
// already does keyboard nav, type-to-filter and option highlighting, and —
// combined with VirtualizedListbox — renders lists of any length (no
// truncation needed) without mounting hundreds of DOM nodes at once.
export default function FacetAutocomplete({ group, selected, onChange, width = 172, fullWidth = false }) {
  const options = useMemo(() => group.buckets.slice().sort((a, b) => b.doc_count - a.doc_count), [group.buckets]);
  const selectedOptions = useMemo(
    () => options.filter((o) => selected.includes(o.key)),
    [options, selected]
  );

  return (
    <Autocomplete
      multiple
      size="small"
      disableCloseOnSelect
      options={options}
      value={selectedOptions}
      isOptionEqualToValue={(o, v) => o.key === v.key}
      getOptionLabel={(o) => o.key || "(leer)"}
      onChange={(_, newValue) => onChange(newValue.map((o) => o.key))}
      renderTags={() => null}
      disableListWrap
      ListboxComponent={VirtualizedListbox}
      slotProps={{ popper: { style: { width: "auto", minWidth: 260 } } }}
      renderOption={(props, option, { selected: isSelected }) => {
        const { key, ...rest } = props;
        return (
          <li key={key} {...rest}>
            <Checkbox size="small" checked={isSelected} sx={{ mr: 1, p: 0.5 }} />
            <Stack direction="row" justifyContent="space-between" sx={{ flex: 1, minWidth: 0 }}>
              <Typography variant="body2" noWrap title={option.key} sx={{ maxWidth: 220 }}>
                {option.key || "(leer)"}
              </Typography>
              <Typography variant="caption" color="text.secondary" sx={{ pl: 1 }}>
                {option.doc_count}
              </Typography>
            </Stack>
          </li>
        );
      }}
      renderInput={(params) => (
        <TextField
          {...params}
          label={selected.length > 0 ? `${group.label} (${selected.length})` : group.label}
          placeholder={options.length > 8 ? "Suchen…" : undefined}
        />
      )}
      sx={{ width: fullWidth ? "100%" : width }}
    />
  );
}
