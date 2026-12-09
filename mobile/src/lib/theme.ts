import { useColorScheme } from 'react-native';

import { useStore } from './store';

// Sensea design tokens (v3).
// Warm paper base, near-black ink, no brand colour of its own: the only loud colours
// come from the user's feelings and outfits. Flat surfaces, thin lines, a little warmth.

export type Palette = {
  scheme: 'dark' | 'light';
  bg: string;
  surface: string; // inputs, sheets
  surfaceHigh: string; // pressed / selected fills
  line: string;
  text: string;
  textDim: string;
  textFaint: string;
  brand: string; // primary action fill (ink)
  onBrand: string; // text on the primary action
  brandSoft: string; // links and small accents
  board: string; // surface outfits are laid on
  paper: string; // photo frames on the board
  boardInk: string;
  glow: string; // soft warm light in the corner of the home screen
  danger: string;
};

// All text colours pass WCAG AA (>= 4.5:1) on bg and surface.
export const LIGHT: Palette = {
  scheme: 'light',
  bg: '#F5F2ED',
  surface: '#FBFAF7',
  surfaceHigh: '#ECE8E1',
  line: '#E2DDD4',
  text: '#141414',
  textDim: '#57534D',
  textFaint: '#6E6A63',
  brand: '#1A1A1A',
  onBrand: '#FFFFFF',
  brandSoft: '#141414',
  board: '#EFEBE4',
  paper: '#FFFFFF',
  boardInk: '#2A2622',
  glow: '#F7C9A8',
  danger: '#B42318',
};

export const DARK: Palette = {
  scheme: 'dark',
  bg: '#111111',
  surface: '#1A1A1A',
  surfaceHigh: '#262626',
  line: '#2E2E2E',
  text: '#F3F1EC',
  textDim: '#B1ADA6',
  textFaint: '#97938C',
  brand: '#F3F1EC',
  onBrand: '#111111',
  brandSoft: '#F3F1EC',
  board: '#1C1C1C',
  paper: '#2A2A2A',
  boardInk: '#2A2622',
  glow: '#5A3A2A',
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
  display: 'Geist_700Bold',
  displayBold: 'Geist_600SemiBold',
  displayMed: 'Geist_500Medium',
  body: 'Geist_400Regular',
  bodyMed: 'Geist_500Medium',
  bodySemi: 'Geist_600SemiBold',
  bodyBold: 'Geist_700Bold',
} as const;

// Type scale (size / line height), Geist everywhere. Use these through <Txt v="..."> rather than raw font sizes.
export const T = {
  display: { fontFamily: F.display, fontSize: 32, lineHeight: 36, letterSpacing: -0.9 },
  h1: { fontFamily: F.display, fontSize: 26, lineHeight: 32, letterSpacing: -0.6 },
  h2: { fontFamily: F.displayBold, fontSize: 21, lineHeight: 26, letterSpacing: -0.3 },
  h3: { fontFamily: F.displayBold, fontSize: 17, lineHeight: 22, letterSpacing: -0.1 },
  body: { fontFamily: F.body, fontSize: 16, lineHeight: 22 },
  bodySemi: { fontFamily: F.bodySemi, fontSize: 16, lineHeight: 22 },
  small: { fontFamily: F.body, fontSize: 14, lineHeight: 19 },
  smallSemi: { fontFamily: F.bodySemi, fontSize: 14, lineHeight: 19 },
  tiny: { fontFamily: F.bodyMed, fontSize: 12, lineHeight: 16 },
  label: { fontFamily: F.bodySemi, fontSize: 12, lineHeight: 16, letterSpacing: 0.9 },
} as const;

/**
 * How far each size may grow with the phone's text size setting: body text follows it fully (up to 2x),
 * big headings a little less so a screen title never takes the whole width.
 */
export const MAX_SCALE: Record<keyof typeof T, number> = {
  display: 1.35,
  h1: 1.4,
  h2: 1.5,
  h3: 1.6,
  body: 2,
  bodySemi: 2,
  small: 2,
  smallSemi: 2,
  tiny: 1.8,
  label: 1.6,
};

/** The filled heart (saved + liked): the one fixed accent colour in the app. */
export const HEART = '#E5484D';

export const R = { chip: 999, button: 12, input: 14, card: 16, board: 16, swatch: 0 } as const;

export const S = { gutter: 20, xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 36 } as const;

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
export const readableOn = (hex: string) => (luminance(hex) > 0.42 ? '#141414' : '#FFFFFF');
export const withAlpha = (hex: string, a: number) =>
  `${hex}${Math.round(a * 255).toString(16).padStart(2, '0')}`;
