import { createTheme } from "@mui/material/styles";

export const theme = createTheme({
  palette: {
    mode: "light",
    primary: {
      main: "#132943",
      light: "#3A5170",
      dark: "#0B1B2E",
      contrastText: "#ffffff",
    },
    secondary: {
      main: "#5C7A99",
    },
    background: {
      default: "#F6F7F9",
      paper: "#ffffff",
    },
    text: {
      primary: "#16202B",
      secondary: "#64707C",
    },
    divider: "#E4E7EB",
  },
  shape: {
    borderRadius: 8,
  },
  typography: {
    fontFamily:
      '"Lato", -apple-system, BlinkMacSystemFont, "Segoe UI", "Helvetica Neue", Arial, sans-serif',
    h6: { fontSize: "1.05rem", fontWeight: 600, letterSpacing: "-0.01em" },
    subtitle1: { fontSize: "0.95rem", fontWeight: 600 },
    subtitle2: { fontSize: "0.8rem", fontWeight: 600 },
    body1: { fontSize: "0.92rem", lineHeight: 1.6 },
    body2: { fontSize: "0.85rem", lineHeight: 1.55 },
    caption: { fontSize: "0.74rem" },
    overline: { fontSize: "0.68rem", fontWeight: 700, letterSpacing: "0.08em" },
    button: { fontSize: "0.85rem" },
  },
  // Kept short and uniform on purpose — this app favors instant, obvious
  // state changes over motion. No bespoke easing curves, no long fades.
  transitions: {
    duration: {
      shortest: 80,
      shorter: 100,
      short: 120,
      standard: 130,
      complex: 150,
      enteringScreen: 120,
      leavingScreen: 100,
    },
  },
  components: {
    MuiButtonBase: {
      defaultProps: { disableRipple: true },
    },
    MuiButton: {
      styleOverrides: {
        root: {
          textTransform: "none",
          fontWeight: 600,
          boxShadow: "none",
          borderRadius: 7,
        },
        contained: {
          boxShadow: "none",
          "&:hover": { boxShadow: "none" },
        },
        outlinedInherit: {
          borderColor: "#D7DCE2",
          color: "#3C4A57",
          "&:hover": { borderColor: "#B9C2CB", backgroundColor: "#F6F7F9" },
        },
      },
    },
    MuiPaper: {
      styleOverrides: {
        root: { backgroundImage: "none" },
      },
    },
    MuiCard: {
      defaultProps: { variant: "outlined" },
      styleOverrides: {
        root: {
          boxShadow: "none",
          borderColor: "#E4E7EB",
          transition: "border-color 100ms, background-color 100ms",
        },
      },
    },
    MuiPopover: {
      defaultProps: { transitionDuration: 100 },
      styleOverrides: {
        paper: { boxShadow: "0 4px 16px rgba(19,41,67,0.12)", border: "1px solid #E4E7EB" },
      },
    },
    MuiDialog: {
      defaultProps: { transitionDuration: 120 },
      styleOverrides: {
        paper: { boxShadow: "0 12px 32px rgba(19,41,67,0.16)" },
      },
    },
    MuiMenu: {
      defaultProps: { transitionDuration: 100 },
    },
    MuiTooltip: {
      defaultProps: { enterDelay: 300, transitionDuration: 80 },
      styleOverrides: {
        tooltip: { backgroundColor: "#16202B", fontSize: "0.72rem" },
      },
    },
    MuiChip: {
      styleOverrides: {
        root: { fontWeight: 500, fontSize: "0.78rem" },
        outlined: { borderColor: "#DEE2E7" },
      },
    },
    MuiTextField: {
      defaultProps: { size: "small" },
    },
    MuiTableCell: {
      styleOverrides: {
        root: { borderColor: "#E4E7EB" },
      },
    },
    MuiDivider: {
      styleOverrides: {
        root: { borderColor: "#E4E7EB" },
      },
    },
  },
});
