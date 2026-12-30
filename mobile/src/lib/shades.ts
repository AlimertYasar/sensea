// The shades offered when the light in a photo made a piece's colour come out wrong: a dark navy sweater read as black.
// Every shade a shop would name, by family from dark to light. The names are in i18n (`shadeNames`).
export const SHADES: [string, string][] = [
  ['black', '#1C1C1E'], ['charcoal', '#36373B'], ['darkgrey', '#55575C'], ['grey', '#9A9AA0'], ['lightgrey', '#C9CACD'], ['white', '#F5F5F2'],
  ['midnight', '#141B2D'], ['navy', '#1F2A44'], ['darkblue', '#2B3A67'], ['denim', '#4A6A96'], ['blue', '#3A6FD8'], ['steel', '#6F8FB0'], ['sky', '#8DB8E0'], ['ice', '#D3E3EE'],
  ['petrol', '#12404A'], ['teal', '#1F6F78'], ['turquoise', '#3FA7A6'], ['mint', '#BFE0D2'],
  ['forest', '#1F3A2C'], ['green', '#3E8E5E'], ['sage', '#9DB09A'], ['darkolive', '#3B3F2A'], ['olive', '#5E6243'], ['khaki', '#8C8A62'],
  ['espresso', '#33241C'], ['brown', '#6B4A34'], ['tan', '#A9784F'], ['camel', '#C19A6B'], ['beige', '#D8C7A8'], ['cream', '#F1E8D6'],
  ['burgundy', '#4A1520'], ['red', '#C8323C'], ['brick', '#9A4330'], ['coral', '#E9796A'], ['orange', '#D9772B'],
  ['mustard', '#C99A2E'], ['yellow', '#F2C230'], ['butter', '#F6E3A1'],
  ['plum', '#3B2140'], ['purple', '#6B4A9A'], ['lilac', '#C3B1DC'], ['rose', '#B85C78'], ['pink', '#E89AB5'], ['blush', '#F3D3DA'],
];

/** Lightness (0-1), chroma and hue (degrees) as the eye sees them (OKLCH). */
export function oklch(hex: string): [number, number, number] {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const v = parseInt(hex.slice(i, i + 2), 16) / 255;
    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  const A = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s;
  const B = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, Math.hypot(A, B), ((Math.atan2(B, A) * 180) / Math.PI + 360) % 360];
}

const NEUTRAL = 0.025; // below this there is no colour to speak of

/** Could the light have made cloth of colour `to` look like `from`? Shades of the same colour, and what loses its colour in the
 *  dark (black, navy, forest, burgundy...) or in glare (white, cream, ice blue...). Black never becomes yellow. */
function confusable(from: string, to: string): boolean {
  const [L, c, h] = oklch(from);
  const [l, k, g] = oklch(to);
  const gap = Math.abs(L - l);
  const turn = Math.abs(((h - g + 540) % 360) - 180);
  if (L < 0.36 && l < 0.38) return c < NEUTRAL || k < NEUTRAL || turn <= 60;
  if (L > 0.86 && l > 0.84 && c < 0.06 && k < 0.06) return true;
  if (c < NEUTRAL) return k < NEUTRAL ? gap < 0.36 : k < 0.07 && gap < 0.12;
  if (k < NEUTRAL) return c < 0.07 && gap < 0.12;
  const muted = L > 0.5 && c < 0.07 ? k < 0.1 : L < 0.5 || k > c * 0.3; // beige isn't a mustard, a yellow isn't a beige
  return turn <= 24 && gap <= 0.42 && muted;
}

/** How far apart two colours are to the eye. */
function apart(a: string, b: string): number {
  const [[L, c, h], [l, k, g]] = [oklch(a), oklch(b)];
  return Math.hypot(L - l, Math.sqrt(Math.max(0, c * c + k * k - 2 * c * k * Math.cos(((h - g) * Math.PI) / 180))));
}

/** The keys and colours close to `hex`, in the order of the list; an unusual colour (neon) gets the three nearest at least. */
export function nearShades(hex: string): [string, string][] {
  const near = SHADES.filter(([, s]) => confusable(hex, s));
  if (near.length >= 3) return near;
  const nearest = [...SHADES].sort((a, b) => apart(hex, a[1]) - apart(hex, b[1])).filter((s) => !near.includes(s)).slice(0, 3 - near.length);
  return SHADES.filter((s) => near.includes(s) || nearest.includes(s));
}

/** Was this colour picked by hand? A colour measured in a photo is practically never exactly one of these. */
export const isShade = (hex: string) => SHADES.some(([, s]) => s === hex.toUpperCase());
