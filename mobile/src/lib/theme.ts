import { useColorScheme } from 'react-native';

import { useStore } from './store';

// Sensea design tokens (v4, "atmospheric").
// The feeling becomes light: screens open on a night-blue sky where the day's feelings run as ribbons of their own
// colour. Everything else is quiet paper and ink with a single accent (amber at night, deep teal by day) for the focus
// ring and selection. Buttons are flat: ink by day, amber at night. Panels are lit from above: a hairline of light on
// top and a soft shadow under.

export type Palette = {
  scheme: 'dark' | 'light';
  // ---- the atmospheric tokens -------------------------------------------
  paper: string; // page
  paper2: string; // panels (top of their gradient), inputs
  paper3: string; // panels (bottom of their gradient), pressed fills
  ink: string;
  ink2: string;
  muted: string;
  rule: string; // 1px lines
  accent: string; // focus ring, selection, progress
  accentInk: string; // text on the accent
  accentSoft: string; // selected pill fill
  action: string; // primary button: ink by day, amber at night
  actionInk: string; // text on it
  segOn: string; // chosen option of a segmented control
  segInk: string; // text on it
  outline: string; // border of quiet (ghost) buttons
  nightTop: string; // the night the light is drawn on (dark in both themes)
  nightLow: string;
  nightInk: string; // text on the night
  nightMuted: string;
  edge: string; // the hairline of light on top of panels
  rim: string; // outline of a colour sample that would melt into the page (see `rimOf`)
  shadow: string; // panel shadow colour
  scrim: string; // behind bottom sheets
  nightGlass: string; // a faint lit fill on the night (avatar)
  capHi: string; // light and shade on round colour caps
  capLo: string;
  nightEdge: string;
  // ---- older names, kept so every screen follows the new palette ----------
  bg: string;
  surface: string; // inputs, sheets
  surfaceHigh: string; // pressed / selected fills
  line: string;
  text: string;
  textDim: string;
  textFaint: string;
  brand: string; // primary action fill (= accent)
  onBrand: string; // text on the primary action
  brandSoft: string; // links and small accents
  board: string; // surface outfits are laid on: light in both themes so white pieces show
  photoFrame: string; // photo frames on the board
  boardInk: string;
  trayHi: string; // drawn-pieces tray: radial, lit at the top
  trayLo: string;
  glow: string;
  danger: string;
};

// Text colours pass WCAG AA (>= 4.5:1) on paper and on paper2/paper3; nightInk/nightMuted on the night.
const DAWN = {
  paper: '#FCF9F3',
  paper2: '#F5F1E9',
  paper3: '#EAE5DB',
  ink: '#13110F',
  ink2: '#302D29',
  muted: '#5E5A53',
  rule: '#E0DCD4',
  accent: '#035F5C',
  accentInk: '#FAF8F4',
  accentSoft: '#D1EBE9',
  action: '#13110F',
  actionInk: '#FCF9F3',
  segOn: '#13110F',
  segInk: '#FCF9F3',
  outline: '#CBC5BA',
  nightTop: '#040913',
  nightLow: '#091521',
  nightInk: '#EFEBE2',
  nightMuted: '#A9B2BE',
  edge: 'rgba(255,255,255,0.5)',
  rim: '#857F76',
  shadow: '#2A231B',
  scrim: 'rgba(19,17,15,0.38)',
  nightGlass: 'rgba(255,255,255,0.1)',
  nightEdge: 'rgba(255,255,255,0.12)',
  capHi: 'rgba(255,255,255,0.38)',
  capLo: 'rgba(0,0,0,0.2)',
};

const NIGHT = {
  paper: '#040810',
  paper2: '#080E18',
  paper3: '#0D1521',
  ink: '#EDE9E1',
  ink2: '#D5D0C7',
  muted: '#9CA5B1',
  rule: '#1F2732',
  accent: '#EDB980',
  accentInk: '#201307',
  accentSoft: '#49331A',
  action: '#EDB980',
  actionInk: '#201307',
  segOn: '#2A323D',
  segInk: '#EDE9E1',
  outline: '#2C3643',
  nightTop: '#02040C',
  nightLow: '#040C17',
  nightInk: '#EFEBE2',
  nightMuted: '#A9B2BE',
  edge: 'rgba(255,255,255,0.08)',
  rim: '#7A8491',
  shadow: '#000000',
  scrim: 'rgba(0,0,0,0.62)',
  nightGlass: 'rgba(255,255,255,0.1)',
  nightEdge: 'rgba(255,255,255,0.12)',
  capHi: 'rgba(255,255,255,0.38)',
  capLo: 'rgba(0,0,0,0.2)',
};

const BOARD = '#EFEBE4';

export const LIGHT: Palette = {
  scheme: 'light',
  ...DAWN,
  bg: DAWN.paper,
  surface: DAWN.paper2,
  surfaceHigh: DAWN.paper3,
  line: DAWN.rule,
  text: DAWN.ink,
  textDim: DAWN.ink2,
  textFaint: DAWN.muted,
  brand: DAWN.accent,
  onBrand: DAWN.accentInk,
  brandSoft: DAWN.ink,
  board: BOARD,
  photoFrame: '#FFFFFF',
  boardInk: '#2A2622',
  trayHi: '#EFEAE1',
  trayLo: '#E4DED3',
  glow: DAWN.accentSoft,
  danger: '#B42318',
};

export const DARK: Palette = {
  scheme: 'dark',
  ...NIGHT,
  bg: NIGHT.paper,
  surface: NIGHT.paper2,
  surfaceHigh: NIGHT.paper3,
  line: NIGHT.rule,
  text: NIGHT.ink,
  textDim: NIGHT.ink2,
  textFaint: NIGHT.muted,
  brand: NIGHT.accent,
  onBrand: NIGHT.accentInk,
  brandSoft: NIGHT.ink,
  board: BOARD,
  photoFrame: '#FFFFFF',
  boardInk: '#2A2622',
  trayHi: '#1B2431',
  trayLo: '#0E1520',
  glow: NIGHT.accentSoft,
  danger: '#FF8A80',
};

/** Current palette, following Profile > Appearance (dark | light | system). */
export function useColors(): Palette {
  const pref = useStore((s) => s.profile.appearance);
  const system = useColorScheme();
  const scheme = pref === 'system' ? (system === 'dark' ? 'dark' : 'light') : pref;
  return scheme === 'light' ? LIGHT : DARK;
}

/** Theme-aware styles: `const useStyles = makeStyles((C) => StyleSheet.create({ ... }))`. */
export function makeStyles<T>(fn: (c: Palette) => T) {
  const cache = new Map<string, T>();
  return function useStyles(): T {
    const c = useColors();
    let s = cache.get(c.scheme);
    if (s === undefined) {
      s = fn(c);
      cache.set(c.scheme, s);
    }
    return s;
  };
}

export const F = {
  display: 'InstrumentSans_400Regular',
  displayBold: 'InstrumentSans_500Medium',
  displayMed: 'InstrumentSans_500Medium',
  body: 'Figtree_400Regular',
  bodyMed: 'Figtree_500Medium',
  bodySemi: 'Figtree_500Medium',
  bodyBold: 'Figtree_600SemiBold',
  brand: 'NunitoSans_800ExtraBold', // only the SENSEA wordmark
} as const;

// Instrument Sans for headings (400; small headings 500), tracking -0.035em, tight leading; Figtree for text.
const track = (size: number) => Math.round(size * -0.035 * 100) / 100;

// Type scale (size / line height). Use these through <Txt v="..."> rather than raw font sizes.
export const T = {
  mood: { fontFamily: F.display, fontSize: 64, lineHeight: 68, letterSpacing: track(64) },
  moodLg: { fontFamily: F.display, fontSize: 72, lineHeight: 76, letterSpacing: track(72) },
  // line height 1.23+: tighter lines cut the dots of Ö, Ü and İ off on the iPhone
  feeling: { fontFamily: F.display, fontSize: 44, lineHeight: 55, letterSpacing: track(44) },
  outfit: { fontFamily: F.display, fontSize: 22, lineHeight: 28, letterSpacing: track(22) },
  display: { fontFamily: F.display, fontSize: 40, lineHeight: 43, letterSpacing: track(40) },
  h1: { fontFamily: F.display, fontSize: 30, lineHeight: 33, letterSpacing: track(30) },
  h2: { fontFamily: F.display, fontSize: 22, lineHeight: 26, letterSpacing: track(22) },
  h3: { fontFamily: F.displayMed, fontSize: 17, lineHeight: 22, letterSpacing: track(17) * 0.6 },
  title: { fontFamily: F.display, fontSize: 17, lineHeight: 22, letterSpacing: -0.3 },
  lead: { fontFamily: F.display, fontSize: 19, lineHeight: 26, letterSpacing: -0.35 },
  input: { fontFamily: F.body, fontSize: 18, lineHeight: 27 },
  body: { fontFamily: F.body, fontSize: 16, lineHeight: 24 },
  bodySemi: { fontFamily: F.bodySemi, fontSize: 16, lineHeight: 24 },
  small: { fontFamily: F.body, fontSize: 14, lineHeight: 20 },
  smallSemi: { fontFamily: F.bodySemi, fontSize: 14, lineHeight: 20 },
  tiny: { fontFamily: F.bodyMed, fontSize: 13, lineHeight: 17 },
  label: { fontFamily: F.bodyMed, fontSize: 13, lineHeight: 17 },
  brand: { fontFamily: F.brand, fontSize: 22, lineHeight: 28, letterSpacing: 2.8 },
  nav: { fontFamily: F.bodyMed, fontSize: 12, lineHeight: 16, letterSpacing: 0.3 },
} as const;

/**
 * How far each size may grow with the phone's text size setting: body text follows it fully (up to 2x),
 * big headings a little less so a screen title never takes the whole width.
 */
export const MAX_SCALE: Record<keyof typeof T, number> = {
  mood: 1.15,
  moodLg: 1.1,
  feeling: 1.25,
  outfit: 1.45,
  display: 1.3,
  h1: 1.35,
  h2: 1.45,
  h3: 1.6,
  title: 1.6,
  lead: 1.6,
  input: 1.6,
  body: 2,
  bodySemi: 2,
  small: 2,
  smallSemi: 2,
  tiny: 1.8,
  label: 1.6,
  brand: 1.15,
  nav: 1.15,
};

/** The filled heart (saved + liked): the one fixed accent colour in the app. */
export const HEART = '#E5484D';

export const R = { chip: 999, pill: 999, button: 999, input: 20, card: 20, panel: 20, board: 6, swatch: 0 } as const;

/** Primary button height. */
export const BUTTON_H = 48;

/**
 * "Lit from above": a soft shadow under a panel (the hairline of light on top is a 1px top border in `edge`).
 * Spread into a style: `{ ...lit(C) }`.
 */
export function lit(C: Palette, depth: 'panel' | 'part' = 'panel') {
  const panel = depth === 'panel';
  const day = C.scheme === 'light'; // a wide shadow looks puffed up on light paper
  return {
    borderTopWidth: 1,
    borderTopColor: C.edge,
    shadowColor: C.shadow,
    shadowOpacity: day ? (panel ? 0.08 : 0.26) : panel ? 0.7 : 0.6,
    shadowRadius: panel ? (day ? 14 : 24) : 9,
    shadowOffset: { width: 0, height: panel ? (day ? 5 : 16) : 6 },
    elevation: panel && !day ? 6 : 3,
  } as const;
}

export const S = { gutter: 20, xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 40, xxxl: 64 } as const;

// ---- colour helpers -------------------------------------------------------
function parse(hex: string): [number, number, number] {
  const h = hex.replace('#', '');
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}
function toHex(r: number, g: number, b: number) {
  const c = (v: number) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0');
  return `#${c(r)}${c(g)}${c(b)}`.toUpperCase();
}
export function mix(a: string, b: string, t: number) {
  const [r1, g1, b1] = parse(a);
  const [r2, g2, b2] = parse(b);
  return toHex(r1 + (r2 - r1) * t, g1 + (g2 - g1) * t, b1 + (b2 - b1) * t);
}
export const shade = (hex: string, t: number) => mix(hex, '#000000', t);
export const tint = (hex: string, t: number) => mix(hex, '#FFFFFF', t);
export function luminance(hex: string) {
  const [r, g, b] = parse(hex).map((v) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
/** Dark ink or white on a colour, whichever has more contrast (calendar days, colour fills). */
export function inkOn(hex: string) {
  const l = luminance(hex);
  return (l + 0.05) / (luminance(DAWN.ink) + 0.05) >= 1.05 / (l + 0.05) ? DAWN.ink : '#FFFFFF';
}
/** Outline for a colour sample (dot, bar, cap): visible when the colour nearly matches the page, e.g. white by day, black at night. */
export function rimOf(C: Palette, hex: string) {
  const [a, b] = [luminance(hex), luminance(C.paper2)];
  const contrast = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
  return { borderWidth: 1, borderColor: contrast < 1.35 ? C.rim : 'transparent' } as const;
}
export const readableOn = (hex: string) => (luminance(hex) > 0.42 ? '#141414' : '#FFFFFF');
export const withAlpha = (hex: string, a: number) =>
  `${hex}${Math.round(a * 255).toString(16).padStart(2, '0')}`;
