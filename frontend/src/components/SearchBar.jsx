import ArticleIcon from "@mui/icons-material/Article";
import FilterAltIcon from "@mui/icons-material/FilterAlt";
import SearchIcon from "@mui/icons-material/Search";
import Autocomplete from "@mui/material/Autocomplete";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Chip from "@mui/material/Chip";
import InputAdornment from "@mui/material/InputAdornment";
import Paper from "@mui/material/Paper";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";

const MODES = [
  { value: "fulltext", label: "Volltext" },
  { value: "semantic", label: "Semantisch" },
  { value: "hybrid", label: "Hybrid" },
  { value: "metadata", label: "Metadaten" },
  { value: "rag", label: "Materialien-Assistent" },
];

const GROUP_LABELS = {
  text: "Ergebnisse",
  attribute: "Filter anwenden",
};

function getOptionLabel(option) {
  if (typeof option === "string") return option;
  if (option.type === "text") return option.title;
  return `${option.label}: ${option.value || "(leer)"}`;
}

function formatDate(iso) {
  if (!iso) return null;
  try {
    return new Date(iso).toLocaleDateString("de-AT");
  } catch {
    return null;
  }
}

function ModeSwitch({ mode, onModeChange }) {
  return (
    <Box
      sx={{
        display: "inline-flex",
        bgcolor: "#EEF1F4",
        borderRadius: 2.5,
        p: "3px",
        gap: "2px",
        maxWidth: "100%",
        overflowX: "auto",
      }}
    >
      {MODES.map((m) => {
        const active = mode === m.value;
        return (
          <Box
            key={m.value}
            component="button"
            type="button"
            onClick={() => onModeChange(m.value)}
            sx={{
              border: "none",
              cursor: "pointer",
              whiteSpace: "nowrap",
              flexShrink: 0,
              bgcolor: active ? "background.paper" : "transparent",
              color: active ? "primary.main" : "text.secondary",
              fontWeight: active ? 600 : 500,
              fontFamily: "inherit",
              fontSize: "0.83rem",
              borderRadius: 2,
              px: 1.75,
              py: 0.7,
              boxShadow: active ? "0 1px 3px rgba(19,41,67,0.14)" : "none",
              transition: "background-color 120ms ease, color 120ms ease, box-shadow 120ms ease",
              "&:hover": active ? {} : { color: "primary.main" },
            }}
          >
            {m.label}
          </Box>
        );
      })}
    </Box>
  );
}

export default function SearchBar({
  query,
  onQueryChange,
  onSubmit,
  mode,
  onModeChange,
  suggestions,
  onSelectTextSuggestion,
  onSelectAttributeSuggestion,
}) {
  return (
    <Paper elevation={0} sx={{ borderBottom: "1px solid", borderColor: "divider", borderRadius: 0 }}>
      <Stack spacing={2} sx={{ px: 4, py: 2.75 }}>
        <Stack direction="row" spacing={1.5} alignItems="stretch">
          <Autocomplete
            freeSolo
            fullWidth
            options={suggestions}
            inputValue={query}
            filterOptions={(x) => x}
            groupBy={(option) => GROUP_LABELS[option.type] || ""}
            getOptionLabel={getOptionLabel}
            isOptionEqualToValue={() => false}
            onInputChange={(_, value, reason) => {
              if (reason === "input") onQueryChange(value);
            }}
            onChange={(_, value) => {
              if (!value) return;
              if (typeof value === "string") {
                onSubmit(value);
              } else if (value.type === "text") {
                onSelectTextSuggestion(value.title);
              } else if (value.type === "attribute") {
                onSelectAttributeSuggestion(value.field, value.value);
              }
            }}
            sx={{ maxWidth: 640 }}
            renderGroup={(params) => (
              <li key={params.key}>
                <Box sx={{ px: 2, py: 0.5, bgcolor: "background.default" }}>
                  <Typography variant="overline" color="text.secondary">
                    {params.group}
                  </Typography>
                </Box>
                <Box component="ul" sx={{ p: 0, m: 0 }}>
                  {params.children}
                </Box>
              </li>
            )}
            renderOption={(props, option) => {
              const { key, ...rest } = props;
              if (option.type === "text") {
                const date = formatDate(option.datum);
                return (
                  <li key={key} {...rest}>
                    <Stack direction="row" spacing={1.25} alignItems="center" sx={{ width: "100%", minWidth: 0 }}>
                      <ArticleIcon fontSize="small" color="action" />
                      <Stack sx={{ flex: 1, minWidth: 0 }}>
                        <Typography variant="body2" noWrap>
                          {option.title}
                        </Typography>
                        <Typography variant="caption" color="text.secondary" noWrap>
                          {[option.art, option.zitation, date].filter(Boolean).join(" · ")}
                        </Typography>
                      </Stack>
                    </Stack>
                  </li>
                );
              }
              return (
                <li key={key} {...rest}>
                  <Stack direction="row" spacing={1.25} alignItems="center" sx={{ width: "100%", minWidth: 0 }}>
                    <FilterAltIcon fontSize="small" color="primary" />
                    <Chip size="small" color="primary" variant="outlined" label={option.label} />
                    <Typography variant="body2" noWrap sx={{ flex: 1, minWidth: 0 }}>
                      {option.value || "(leer)"}
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                      {option.doc_count}
                    </Typography>
                  </Stack>
                </li>
              );
            }}
            renderInput={(params) => (
              <TextField
                {...params}
                size="medium"
                placeholder='Suchbegriff eingeben… (z. B. „Pflegepersonal Engpass“)'
                InputProps={{
                  ...params.InputProps,
                  startAdornment: (
                    <InputAdornment position="start">
                      <SearchIcon fontSize="small" sx={{ color: "text.secondary" }} />
                    </InputAdornment>
                  ),
                  sx: { bgcolor: "background.paper" },
                }}
              />
            )}
          />
          <Button variant="contained" onClick={() => onSubmit()} sx={{ px: 3, height: "auto" }}>
            Suchen
          </Button>
        </Stack>

        <ModeSwitch mode={mode} onModeChange={onModeChange} />
      </Stack>
    </Paper>
  );
}
