import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import Button from "@mui/material/Button";
import Grid from "@mui/material/Grid";
import Typography from "@mui/material/Typography";
import FacetAutocomplete from "./FacetAutocomplete.jsx";

export default function MoreFiltersDialog({ open, onClose, groups, filters, onSetFacetValues }) {
  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>Weitere Filter</DialogTitle>
      <DialogContent>
        {groups.length === 0 ? (
          <Typography variant="body2" color="text.secondary">
            Keine weiteren Filter mit Werten vorhanden.
          </Typography>
        ) : (
          <Grid container spacing={2} sx={{ mt: 0.5 }}>
            {groups.map((group) => (
              <Grid item xs={6} key={group.field}>
                <FacetAutocomplete
                  group={group}
                  selected={filters[group.field] || []}
                  onChange={(keys) => onSetFacetValues(group.field, keys)}
                  fullWidth
                />
              </Grid>
            ))}
          </Grid>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Schließen</Button>
      </DialogActions>
    </Dialog>
  );
}
