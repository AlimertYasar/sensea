// The feeling drawn as light: pure maths for <MoodLight> (no React Native imports, so `node --test` can run it).
// Each feeling in the mix becomes ribbons of its colour, as many as its share (share x 10, at least 2). A ribbon is a
// long sine-based curve; the view draws it as a thin bright line with a wide, faint haze.

export type Mood = { key: string; share: number };
export type MoodColor = { color: string; share: number };

export type Ribbon = {
  color: string;
  /** vertical centre, as a fraction of the height */
  base: number;
  amp: number;
  freq: number;
  phase: number;
  /** radians per millisecond (before the x6 in ribbonY) */
  speed: number;
  /** line width, px */
  width: number;
  /** haze width, px */
  haze: number;
  /** line opacity; the haze is 6% of it */
  alpha: number;
  /** secondary sine amplitude (defaults to 0.012) */
  wobble?: number;
  /** the feeling it stands for, so one can be picked out of the light (`pick` in <MoodLight>) */
  group?: string;
};

/** What is left of the ribbons that weren't picked. */
export const DIMMED = 0.1;

/** Frames per second the light is drawn at, at most (battery). */
export const MAX_FPS = 30;
export const FRAME_MS = 1000 / MAX_FPS;
/** How many feelings are drawn, at most. */
export const MAX_MOODS = 4;

/** A small deterministic random generator (Park-Miller), so a given seed always draws the same light. */
export function seeded(seed: number) {
  let s = Math.abs(Math.floor(seed)) % 2147483647 || 1;
  return () => (s = (s * 16807) % 2147483647) / 2147483647;
}

/** A stable seed from a string (an entry id), so each entry keeps its own light. */
export function seedOf(id: string): number {
  let h = 2166136261;
  for (let i = 0; i < id.length; i++) {
    h ^= id.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return (h >>> 0) % 2147483646 || 7;
}

/** Ribbons for one feeling: its share x 10, at least 2. */
export const ribbonCount = (share: number) => Math.max(2, Math.round(share * 10));

/** The strongest feelings (up to MAX_MOODS), shares re-scaled to add up to 1; zero and negative shares are dropped. */
export function normalizeMoods(moods: Mood[], max = MAX_MOODS): Mood[] {
  const kept = moods
    .filter((m) => Number.isFinite(m.share) && m.share > 0)
    .sort((a, b) => b.share - a.share)
    .slice(0, max);
  const total = kept.reduce((n, m) => n + m.share, 0);
  return total > 0 ? kept.map((m) => ({ key: m.key, share: m.share / total })) : [];
}

/** An entry's feelings ({ key, score }) as moods. */
export const moodsOf = (emotions: { key: string; score: number }[]) =>
  normalizeMoods(emotions.map((e) => ({ key: e.key, share: e.score })));

/** No feeling yet (a first visit): calm, neutral ribbons. */
export const CALM_MOODS: Mood[] = [
  { key: 'calm', share: 0.5 },
  { key: 'tired', share: 0.5 },
];

/** A month's light: every feeling of every entry between `from` and `to` (ms), scores summed. */
export function monthMoods(
  entries: { createdAt: number; rec: { emotions: { key: string; score: number }[] } }[],
  from: number,
  to: number,
): Mood[] {
  const sum = new Map<string, number>();
  for (const e of entries) {
    if (e.createdAt < from || e.createdAt >= to) continue;
    for (const m of e.rec.emotions) if (m.score > 0) sum.set(m.key, (sum.get(m.key) ?? 0) + m.score);
  }
  return normalizeMoods([...sum].map(([key, share]) => ({ key, share })));
}

// ---- colour -----------------------------------------------------------------
function rgb(hex: string): [number, number, number] {
  const h = hex.replace('#', '');
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}
function lum([r, g, b]: [number, number, number]) {
  const f = (v: number) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
}
const hex2 = (v: number) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0');

/**
 * A feeling's colour as light: dark feelings (anxious, sad) are lifted toward white until they glow on the night
 * (relative luminance at least `min`); bright ones are kept as they are.
 */
export function glowColor(hex: string, min = 0.2): string {
  const c = rgb(hex);
  if (lum(c) >= min) return `#${hex2(c[0])}${hex2(c[1])}${hex2(c[2])}`.toUpperCase();
  let lo = 0;
  let hi = 1;
  for (let i = 0; i < 18; i++) {
    const t = (lo + hi) / 2;
    const m = c.map((v) => v + (255 - v) * t) as [number, number, number];
    if (lum(m) >= min) hi = t;
    else lo = t;
  }
  const m = c.map((v) => v + (255 - v) * hi);
  return `#${hex2(m[0])}${hex2(m[1])}${hex2(m[2])}`.toUpperCase();
}

// ---- the ribbons --------------------------------------------------------------
/**
 * The ribbons for a mix of feelings. `horizon` is where the light sits (fraction of the height; above 1 pushes it
 * down so only its top shows). Same input, same ribbons.
 */
export function buildRibbons(moods: MoodColor[], seed: number, horizon: number): Ribbon[] {
  const rnd = seeded(seed);
  const out: Ribbon[] = [];
  moods.forEach((m, mi) => {
    const n = ribbonCount(m.share);
    for (let i = 0; i < n; i++) {
      out.push({
        color: m.color,
        base: horizon - 0.32 * m.share - mi * 0.06 + (rnd() - 0.5) * 0.22,
        amp: 0.05 + rnd() * 0.12,
        freq: 0.6 + rnd() * 1.2,
        phase: rnd() * Math.PI * 2,
        speed: 0.00006 + rnd() * 0.00008,
        width: 0.6 + rnd() * 1.6,
        haze: 18 + rnd() * 40,
        alpha: Math.min(1, 0.35 + m.share * 0.5),
      });
    }
  });
  return out;
}

/**
 * Intro ribbons following the exact 3-page intro light spec: round(share * 11) ribbons per colour,
 * seeded deterministically so every open shows the same light.
 */
export function buildIntroRibbons(moods: MoodColor[], seed: number, horizon: number): Ribbon[] {
  const rnd = seeded(seed);
  const out: Ribbon[] = [];
  moods.forEach((m, mi) => {
    const n = Math.round(m.share * 11);
    for (let i = 0; i < n; i++) {
      out.push({
        color: m.color,
        base: horizon - mi * 0.04 + (rnd() - 0.5) * 0.2,
        amp: 0.03 + rnd() * 0.08,
        freq: 0.6 + rnd() * 1.2,
        phase: rnd() * Math.PI * 2,
        speed: (0.0004 + rnd() * 0.0005) / 6,
        width: 0.7 + rnd() * 1.7,
        haze: 20 + rnd() * 44,
        alpha: Math.min(1, 0.4 + m.share * 0.5),
        wobble: 0.01,
      });
    }
  });
  return out;
}

/** Height of a ribbon (fraction of the canvas height) at u (0..1 across) and time t (ms). Runs on the UI thread too. */
export function ribbonY(r: Ribbon, u: number, t: number): number {
  'worklet';
  const ph = r.phase + t * r.speed * 6;
  return r.base + Math.sin(u * Math.PI * r.freq + ph) * r.amp + Math.sin(u * 7 + ph * 0.7) * (r.wobble ?? 0.012);
}

/** The points of a ribbon across a w x h canvas, every `step` px, a little past both edges. */
export function ribbonPoints(r: Ribbon, w: number, h: number, t: number, step = 8): [number, number][] {
  'worklet';
  const pts: [number, number][] = [];
  for (let x = -20; x <= w + 20; x += step) pts.push([x, ribbonY(r, w > 0 ? x / w : 0, t) * h]);
  return pts;
}

/**
 * True when a new frame is due (capped at MAX_FPS). Phones restart the clock at 0 every time the light is stopped
 * and started again; without the `now < last` part it would stay frozen until the clock caught up.
 */
export function frameDue(last: number, now: number): boolean {
  'worklet';
  return now < last || now - last >= FRAME_MS - 1;
}
