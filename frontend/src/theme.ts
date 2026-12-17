import { createTheme, MantineColorsTuple } from "@mantine/core";

// Escala pastel alrededor del verde principal #8FBF9F
const lvGreen: MantineColorsTuple = [
  "#F4FAF5",
  "#DCEBDD",
  "#C5DFC8",
  "#A9CFAF",
  "#8FBF9F",
  "#6FA882",
  "#568A68",
  "#426B50",
  "#2F3B33",
  "#1E2822",
];

const lvYellow: MantineColorsTuple = [
  "#FBF3D5",
  "#F3E3A1",
  "#E8D478",
  "#D4BE55",
  "#BFA63A",
  "#9A862E",
  "#766824",
  "#544A1A",
  "#383212",
  "#1F1C0A",
];

export const theme = createTheme({
  fontFamily: "Nunito, system-ui, sans-serif",
  headings: { fontFamily: "Nunito, system-ui, sans-serif", fontWeight: "700" },
  primaryColor: "lvGreen",
  colors: {
    lvGreen,
    lvYellow,
  },
  defaultRadius: "lg",
  white: "#FFFDF8",
  black: "#2F3B33",
  primaryShade: 4,
  shadows: {
    xs: "0 1px 2px rgba(47, 59, 51, 0.04)",
    sm: "0 2px 8px rgba(47, 59, 51, 0.06)",
    md: "0 4px 16px rgba(47, 59, 51, 0.07)",
  },
  components: {
    Card: {
      defaultProps: { radius: "lg", padding: "md", withBorder: true },
      styles: {
        root: {
          backgroundColor: "var(--lv-card)",
          borderColor: "var(--lv-border)",
          boxShadow: "var(--lv-shadow)",
        },
      },
    },
    Button: {
      defaultProps: { radius: "md" },
      styles: {
        root: { fontWeight: 700 },
      },
    },
    TextInput: {
      styles: {
        input: {
          backgroundColor: "var(--lv-card)",
          borderColor: "var(--lv-border)",
        },
        label: { color: "var(--lv-text)", fontWeight: 600 },
      },
    },
    Select: {
      styles: {
        input: {
          backgroundColor: "var(--lv-card)",
          borderColor: "var(--lv-border)",
        },
        label: { color: "var(--lv-text)", fontWeight: 600 },
        dropdown: {
          backgroundColor: "var(--lv-card)",
          borderColor: "var(--lv-border)",
        },
      },
    },
    NumberInput: {
      styles: {
        input: {
          backgroundColor: "var(--lv-card)",
          borderColor: "var(--lv-border)",
        },
        label: { color: "var(--lv-text)", fontWeight: 600 },
      },
    },
    Drawer: {
      styles: {
        content: { backgroundColor: "var(--lv-bg)" },
        header: { backgroundColor: "var(--lv-bg)" },
        title: { color: "var(--lv-text)", fontWeight: 700 },
      },
    },
  },
});
