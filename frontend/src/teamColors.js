// Per-team identity colours. `primary` is the headline kit colour (used for the
// page-side tint); `secondary` is a contrasting fallback. The UI accent is
// derived to stay readable on the light canvas — e.g. white/yellow teams get a
// darker accent for text & chart lines while still tinting their side correctly.

export const TEAM_COLORS = {
  England:        { primary: "#ffffff", secondary: "#cf142b" },
  Portugal:       { primary: "#c8102e", secondary: "#005826" },
  Brazil:         { primary: "#ffdf00", secondary: "#009739" },
  Argentina:      { primary: "#6cace4", secondary: "#0b3d91" },
  France:         { primary: "#21304f", secondary: "#ef4135" },
  Spain:          { primary: "#c60b1e", secondary: "#ffc400" },
  Germany:        { primary: "#161616", secondary: "#dd0000" },
  Netherlands:    { primary: "#ff6a00", secondary: "#21468b" },
  Italy:          { primary: "#0f3d8c", secondary: "#0a5c36" },
  Belgium:        { primary: "#c8102e", secondary: "#fdda24" },
  Croatia:        { primary: "#e2122a", secondary: "#0b4ea2" },
  Uruguay:        { primary: "#5bace4", secondary: "#101820" },
  Mexico:         { primary: "#006847", secondary: "#ce1126" },
  "United States":{ primary: "#0a3161", secondary: "#b31942" },
  Japan:          { primary: "#0033a0", secondary: "#bc002d" },
  Morocco:        { primary: "#c1272d", secondary: "#006233" },
  Colombia:       { primary: "#fcd116", secondary: "#003893" },
  Ecuador:        { primary: "#ffd100", secondary: "#0072ce" },
  Switzerland:    { primary: "#d52b1e", secondary: "#1a1a1a" },
  Norway:         { primary: "#ba0c2f", secondary: "#00205b" },
  Turkey:         { primary: "#e30a17", secondary: "#1a1a1a" },
  Denmark:        { primary: "#c8102e", secondary: "#ffffff" },
  Poland:         { primary: "#dc143c", secondary: "#1a1a1a" },
  Senegal:        { primary: "#00853f", secondary: "#fdef42" },
  "South Korea":  { primary: "#c60c30", secondary: "#003478" },
  "Saudi Arabia": { primary: "#006c35", secondary: "#1a1a1a" },
  Australia:      { primary: "#00843d", secondary: "#ffcd00" },
  Canada:         { primary: "#d52b1e", secondary: "#1a1a1a" },
  Ghana:          { primary: "#006b3f", secondary: "#fcd116" },
  Nigeria:        { primary: "#008751", secondary: "#1a8a4a" },
  Egypt:          { primary: "#ce1126", secondary: "#1a1a1a" },
  Iran:           { primary: "#239f40", secondary: "#da0000" },
  Qatar:          { primary: "#8a1538", secondary: "#1a1a1a" },
  Serbia:         { primary: "#c6363c", secondary: "#0c4076" },
  Wales:          { primary: "#c8102e", secondary: "#00ab39" },
  Scotland:       { primary: "#0065bf", secondary: "#1a1a1a" },
  Austria:        { primary: "#ed2939", secondary: "#1a1a1a" },
  Ukraine:        { primary: "#0057b7", secondary: "#ffd700" },
  Sweden:         { primary: "#1b6ca8", secondary: "#fecc02" },
  Greece:         { primary: "#0d5eaf", secondary: "#1a73d6" },
  "Czech Republic":{ primary: "#d7141a", secondary: "#11457e" },
  Peru:           { primary: "#d91023", secondary: "#1a1a1a" },
  Chile:          { primary: "#0039a6", secondary: "#d52b1e" },
  Paraguay:       { primary: "#da121a", secondary: "#0038a8" },
  Panama:         { primary: "#005293", secondary: "#db0000" },
  "Costa Rica":   { primary: "#002b7f", secondary: "#ce1126" },
  Cameroon:       { primary: "#007a5e", secondary: "#ce1126" },
  "Ivory Coast":  { primary: "#f17a00", secondary: "#009e60" },
  Tunisia:        { primary: "#e70013", secondary: "#1a1a1a" },
  Algeria:        { primary: "#007a3d", secondary: "#d21034" },
  "DR Congo":     { primary: "#2596be", secondary: "#f7d618" },
  Uzbekistan:     { primary: "#1eb53a", secondary: "#0099b5" },
};

const DEFAULT = { primary: "#64748b", secondary: "#334155" };

// ---- colour math ----------------------------------------------------------
function toRgb(hex) {
  const h = hex.replace("#", "");
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
}
function toHex([r, g, b]) {
  return "#" + [r, g, b].map((v) => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, "0")).join("");
}
function luminance(hex) {
  const [r, g, b] = toRgb(hex).map((v) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
function mix(a, b, t) {
  const ca = toRgb(a), cb = toRgb(b);
  return toHex(ca.map((v, i) => v + (cb[i] - v) * t));
}
const lighten = (hex, t) => mix(hex, "#ffffff", t);
const darken = (hex, t) => mix(hex, "#0c1116", t);

// A UI-safe accent: dark enough to read as text / a line on the light canvas.
function uiAccent({ primary, secondary }) {
  if (luminance(primary) <= 0.5) return primary;
  if (luminance(secondary) <= 0.5) return secondary;
  return darken(primary, 0.5);
}

export function teamColor(name) {
  return TEAM_COLORS[name] || DEFAULT;
}

// The single canonical colour for a team — used identically for the page tint,
// buttons, cards, chart and picker swatch (no more two-colours-per-team).
export function teamAccent(name) {
  return uiAccent(teamColor(name));
}

// Build the full set of CSS custom properties for a home/away matchup.
export function paletteVars(homeName, awayName) {
  const h = teamColor(homeName);
  const a = teamColor(awayName);
  const hu = uiAccent(h);
  const au = uiAccent(a);

  // Side tint: stronger floor so saturated dark kits (reds, navies) read
  // clearly on paper, scaling up for pale kits (white/yellow) that need more
  // alpha. Capped so pale teams don't wash the canvas out completely.
  const tint = (hex) => {
    const [r, g, b] = toRgb(hex);
    const alpha = Math.min(0.6, 0.34 + luminance(hex) * 0.32).toFixed(3);
    return `rgba(${r},${g},${b},${alpha})`;
  };

  // Tint uses the SAME accent colour as the buttons/cards — one colour per team.
  return {
    "--home": hu,
    "--home-2": lighten(hu, 0.16),
    "--home-soft": tint(hu),
    "--away": au,
    "--away-2": lighten(au, 0.16),
    "--away-soft": tint(au),
    "--on-accent": luminance(hu) > 0.55 ? "#141a1f" : "#ffffff",
    "--home-tint": tint(hu),
    "--away-tint": tint(au),
  };
}
