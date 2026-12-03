// Same look as the desktop app: a shared navy/glass base plus six accent
// colours (lotus/ui/theme.py BASE + ACCENTS). The accent names are synced
// between devices through the optional Lotus account.
export type ThemeName = "purple" | "blue" | "red" | "pink" | "green" | "orange";

const BASE = {
  bg: "#060816",
  surface: "#0c1230",
  surfaceAlt: "#0e1430",
  surfaceHi: "#111938",
  border: "#1f2850",
  borderStrong: "#2c3666",
  input: "#0e1430",
  text: "#e8ecff",
  textSoft: "#c3c9e6",
  muted: "#9aa3c7",
  dim: "#8a93b8",
  onAccent: "#ffffff",
  success: "#34d399",
  info: "#60a5fa",
  warning: "#fb923c",
  danger: "#fda4af",
  dangerBg: "#1a1230",
  dangerBorder: "#5b2a3a",
};

const ACCENTS: Record<ThemeName, { accentFrom: string; accentTo: string; glow: string; accentSoft: string }> = {
  purple: { accentFrom: "#4f35e0", accentTo: "#7c5cff", glow: "#c4b5fd", accentSoft: "rgba(124, 92, 255, 0.16)" },
  blue: { accentFrom: "#2448d8", accentTo: "#3d6bff", glow: "#67e8f9", accentSoft: "rgba(61, 107, 255, 0.16)" },
  red: { accentFrom: "#b3202b", accentTo: "#e23b47", glow: "#fda4af", accentSoft: "rgba(226, 59, 71, 0.15)" },
  pink: { accentFrom: "#a3226e", accentTo: "#d63d92", glow: "#f9a8d4", accentSoft: "rgba(214, 61, 146, 0.15)" },
  green: { accentFrom: "#035e46", accentTo: "#047857", glow: "#6ee7b7", accentSoft: "rgba(16, 185, 129, 0.14)" },
  orange: { accentFrom: "#a8430a", accentTo: "#c2540a", glow: "#fdba74", accentSoft: "rgba(249, 115, 22, 0.14)" },
};

export type Palette = typeof BASE & (typeof ACCENTS)["purple"] & {
  // short aliases used across the screens
  panel: string;
  accent: string;
  accentLight: string;
  sub: string;
};

export const THEME_NAMES = Object.keys(ACCENTS) as ThemeName[];

export const PALETTES = Object.fromEntries(
  THEME_NAMES.map((name) => {
    const a = ACCENTS[name];
    const p: Palette = { ...BASE, ...a, panel: BASE.surface, accent: a.accentTo, accentLight: a.glow, sub: BASE.muted };
    return [name, p];
  }),
) as Record<ThemeName, Palette>;

export function isThemeName(value: unknown): value is ThemeName {
  return typeof value === "string" && (THEME_NAMES as string[]).includes(value);
}
