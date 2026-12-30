// "Find your style": which outfit cards to show, how the answers add up, and the resulting style mix.
// Pure functions; the list of styles comes in as an argument (STYLES), so new styles join by themselves.
import { GARMENT_SLOTS } from './catalog.ts';
import { basic, WOMENSWEAR_EXTRA } from './garmentTypes.ts';
import type { Fit, Slot, Style } from './types';

export type Answer = 'yes' | 'maybe' | 'no';
export type Weights = Partial<Record<Style, number>>;

export interface QuizCard {
  id: string;
  /** clothing sections this card is shown in */
  fits: Fit[];
  /** [garment type, colour]: neutral tones of the style itself, never a feeling's colour */
  pieces: [string, string][];
  /** how much this look says about each style (1 = this is that style) */
  weights: Weights;
}
export type Answered = { card: QuizCard; answer: Answer };

export const QUIZ_LENGTH = 16;
/** The first cards show every style at least once; the rest tell the leading ones apart. */
export const OPENING = 12;
export const TOP = 3;
const POINTS: Record<Answer, number> = { yes: 1, maybe: 0, no: -0.6 };
/** From this weight up a card counts as showing a style. */
export const SHOWS = 0.4;

const W: Fit[] = ['womenswear'];
const M: Fit[] = ['menswear'];
const WM: Fit[] = ['womenswear', 'menswear'];

// Neutrals the looks are built from
const WHITE = '#F3F1EC';
const CREAM = '#E9DFCB';
const CAMEL = '#B8946A';
const TAN = '#8A5A36';
const BROWN = '#4A3224';
const STONE = '#B9B2A5';
const GREY = '#8C8F94';
const COAL = '#3A3D42';
const BLACK = '#1B1B1E';
const NAVY = '#222C44';
const DENIM = '#5E7C9F';
const INDIGO = '#2E3F5C';
const OLIVE = '#5A5C42';

/**
 * Each look has to be told apart from its neighbours: old money is camel, cream and texture (polo, cable knit, loafers)
 * where classic is dark tailoring (blazer, crisp shirt); minimal is tonal without accessories where casual is denim;
 * sporty is training wear where streetwear is hooded layers, denim, boots and headwear.
 */
// Every card is shown on a model: backend/evals/look_photos.py describes the same looks and makes the photos.
export const CARDS: QuizCard[] = [
  // ---- casual: denim, tees, canvas shoes
  { id: 'casual-denim', fits: M, pieces: [['tshirt', WHITE], ['jeans', DENIM], ['sneakers', WHITE], ['belt', TAN]], weights: { casual: 1 } },
  { id: 'casual-tee', fits: W, pieces: [['tshirt', WHITE], ['jeans', DENIM], ['sneakers', WHITE], ['bag', STONE]], weights: { casual: 1 } },
  { id: 'casual-shirt', fits: M, pieces: [['jacket', DENIM], ['longsleeve', CREAM], ['trousers', STONE], ['sneakers', WHITE]], weights: { casual: 1, classic: 0.1 } },
  { id: 'casual-cardigan', fits: W, pieces: [['cardigan', STONE], ['tshirt', WHITE], ['jeans', DENIM], ['boots', TAN]], weights: { casual: 1, old_money: 0.15 } },
  { id: 'casual-shorts', fits: M, pieces: [['shirt', DENIM], ['shorts', STONE], ['sneakers', WHITE], ['cap', NAVY]], weights: { casual: 1, sporty: 0.1 } },
  { id: 'casual-skirt', fits: W, pieces: [['tshirt', GREY], ['skirt', DENIM], ['sneakers', WHITE], ['bag', TAN]], weights: { casual: 1 } },
  // ---- sporty: training wear
  { id: 'sporty-track', fits: WM, pieces: [['jacket', COAL], ['tank', WHITE], ['joggers', COAL], ['sneakers', WHITE]], weights: { sporty: 1 } },
  { id: 'sporty-run', fits: WM, pieces: [['tshirt', GREY], ['shorts', BLACK], ['sneakers', GREY], ['watch', BLACK]], weights: { sporty: 1 } },
  { id: 'sporty-gym', fits: M, pieces: [['puffer', NAVY], ['longsleeve', GREY], ['joggers', BLACK], ['sneakers', WHITE]], weights: { sporty: 1, streetwear: 0.15 } },
  { id: 'sporty-studio', fits: W, pieces: [['tank', BLACK], ['joggers', GREY], ['sneakers', WHITE], ['bag', BLACK]], weights: { sporty: 1 } },
  // ---- old money: camel and cream, knit polos, loafers
  { id: 'old-polo', fits: M, pieces: [['polo', CREAM], ['trousers', CAMEL], ['loafers', TAN], ['belt', TAN]], weights: { old_money: 1, classic: 0.15 } },
  { id: 'old-knit', fits: WM, pieces: [['coat', CAMEL], ['knit', CREAM], ['trousers', CREAM], ['loafers', BROWN]], weights: { old_money: 1, minimal: 0.15 } },
  { id: 'old-cardigan', fits: M, pieces: [['cardigan', NAVY], ['shirt', WHITE], ['trousers', CREAM], ['loafers', TAN]], weights: { old_money: 1, classic: 0.3 } },
  { id: 'old-skirt', fits: W, pieces: [['knit', CREAM], ['skirt', CAMEL], ['loafers', BROWN], ['necklace', CREAM]], weights: { old_money: 1 } },
  { id: 'old-blouse', fits: W, pieces: [['cardigan', CREAM], ['blouse', WHITE], ['trousers', CAMEL], ['loafers', TAN]], weights: { old_money: 1, classic: 0.2 } },
  // ---- classic: dark tailoring
  { id: 'classic-suit', fits: M, pieces: [['blazer', NAVY], ['shirt', WHITE], ['trousers', NAVY], ['loafers', BLACK]], weights: { classic: 1 } },
  { id: 'classic-coat', fits: M, pieces: [['coat', COAL], ['shirt', WHITE], ['trousers', GREY], ['boots', BLACK]], weights: { classic: 1 } },
  { id: 'classic-grey', fits: M, pieces: [['blazer', GREY], ['shirt', WHITE], ['jeans', INDIGO], ['loafers', BROWN]], weights: { classic: 1, casual: 0.2 } },
  { id: 'classic-heels', fits: W, pieces: [['blazer', NAVY], ['blouse', WHITE], ['trousers', NAVY], ['heels', BLACK]], weights: { classic: 1 } },
  { id: 'classic-dress', fits: W, pieces: [['dress', NAVY], ['blazer', COAL], ['heels', BLACK], ['watch', GREY]], weights: { classic: 1 } },
  { id: 'classic-trench', fits: W, pieces: [['coat', STONE], ['shirt', WHITE], ['jeans', INDIGO], ['heels', BLACK]], weights: { classic: 1, old_money: 0.15 } },
  // ---- minimal: one tone, few pieces
  { id: 'minimal-black', fits: WM, pieces: [['knit', BLACK], ['trousers', BLACK], ['boots', BLACK]], weights: { minimal: 1 } },
  { id: 'minimal-white', fits: WM, pieces: [['tshirt', WHITE], ['trousers', BLACK], ['sneakers', WHITE]], weights: { minimal: 1, casual: 0.15 } },
  { id: 'minimal-grey', fits: M, pieces: [['coat', GREY], ['longsleeve', GREY], ['trousers', COAL], ['sneakers', WHITE]], weights: { minimal: 1 } },
  { id: 'minimal-dress', fits: W, pieces: [['coat', BLACK], ['dress', BLACK], ['boots', BLACK]], weights: { minimal: 1 } },
  // ---- streetwear: hooded layers, headwear, heavy shoes
  { id: 'street-hoodie', fits: WM, pieces: [['hoodie', GREY], ['jeans', BLACK], ['sneakers', BLACK], ['cap', BLACK]], weights: { streetwear: 1 } },
  { id: 'street-puffer', fits: WM, pieces: [['puffer', BLACK], ['hoodie', STONE], ['joggers', OLIVE], ['boots', BLACK]], weights: { streetwear: 1 } },
  { id: 'street-varsity', fits: M, pieces: [['jacket', OLIVE], ['hoodie', BLACK], ['jeans', INDIGO], ['sneakers', BLACK], ['beanie', BLACK]], weights: { streetwear: 1 } },
  { id: 'street-shades', fits: W, pieces: [['jacket', BLACK], ['tank', WHITE], ['joggers', OLIVE], ['sneakers', WHITE], ['sunglasses', BLACK]], weights: { streetwear: 1 } },
  // The styles added in December 2026. The second style of a card lets the opening show every style.
  { id: 'clean-white', fits: WM, pieces: [['tshirt', WHITE], ['trousers', STONE], ['sneakers', WHITE], ['watch', GREY]], weights: { clean: 1, minimal: 0.4 } },
  { id: 'clean-knit', fits: WM, pieces: [['half_zip', CREAM], ['jeans', DENIM], ['sneakers', WHITE]], weights: { clean: 1, casual: 0.3 } },
  { id: 'stockholm-coat', fits: WM, pieces: [['coat', COAL], ['knit', GREY], ['jeans', DENIM], ['sneakers', CREAM], ['scarf', STONE]], weights: { stockholm: 1, minimal: 0.3 } },
  { id: 'stockholm-wide', fits: WM, pieces: [['trench', STONE], ['tshirt', WHITE], ['wide_trousers', BLACK], ['loafers', BLACK]], weights: { stockholm: 1, classic: 0.2 } },
  { id: 'downtown-leather', fits: WM, pieces: [['leather_jacket', BLACK], ['tshirt', WHITE], ['jeans', COAL], ['chelsea', BLACK], ['sunglasses', BLACK]], weights: { downtown: 1, starboy: 0.4, mob_wife: 0.2 } },
  { id: 'downtown-bomber', fits: WM, pieces: [['bomber', BLACK], ['tank', GREY], ['baggy_jeans', DENIM], ['sneakers', WHITE]], weights: { downtown: 1, streetwear: 0.3 } },
  // menswear
  { id: 'vintage-camp', fits: M, pieces: [['camp_shirt', CREAM], ['pleated_trousers', BROWN], ['loafers', BROWN], ['belt', TAN]], weights: { vintage: 1, old_money: 0.2 } },
  { id: 'vintage-work', fits: M, pieces: [['work_jacket', TAN], ['henley', CREAM], ['jeans', INDIGO], ['work_boots', BROWN]], weights: { vintage: 1, casual: 0.4 } },
  { id: 'starboy-varsity', fits: M, pieces: [['varsity', BLACK], ['tshirt', WHITE], ['baggy_jeans', COAL], ['chunky_sneakers', WHITE], ['sunglasses', BLACK]], weights: { starboy: 1, y2k: 0.4 } },
  { id: 'starboy-tank', fits: M, pieces: [['leather_jacket', BROWN], ['tank', WHITE], ['baggy_jeans', DENIM], ['high_tops', BLACK], ['bracelet', GREY]], weights: { starboy: 1, downtown: 0.3 } },
  { id: 'techwear-shell', fits: M, pieces: [['raincoat', BLACK], ['zip_hoodie', COAL], ['cargo', BLACK], ['runners', BLACK], ['messenger_bag', BLACK]], weights: { techwear: 1, streetwear: 0.3 } },
  { id: 'techwear-gilet', fits: M, pieces: [['gilet', BLACK], ['longsleeve', COAL], ['cargo', OLIVE], ['work_boots', BLACK], ['cap', BLACK]], weights: { techwear: 1, sporty: 0.4 } },
  { id: 'y2k-jersey', fits: M, pieces: [['jersey', GREY], ['long_denim_shorts', DENIM], ['chunky_sneakers', WHITE], ['cap', BLACK]], weights: { y2k: 1, streetwear: 0.3 } },
  { id: 'y2k-track', fits: M, pieces: [['track_jacket', NAVY], ['tshirt', WHITE], ['baggy_jeans', DENIM], ['chunky_sneakers', GREY]], weights: { y2k: 1, sporty: 0.3 } },
  { id: 'elegant-db', fits: M, pieces: [['db_blazer', NAVY], ['turtleneck', CREAM], ['pleated_trousers', GREY], ['oxfords', BLACK]], weights: { elegant: 1, classic: 0.4 } },
  { id: 'elegant-waistcoat', fits: M, pieces: [['coat', BLACK], ['waistcoat', COAL], ['pleated_trousers', COAL], ['oxfords', BLACK], ['tie', BLACK]], weights: { elegant: 1, old_money: 0.2 } },
  // womenswear
  { id: 'coastal-linen', fits: W, pieces: [['linen_shirt', WHITE], ['linen_pants', CREAM], ['espadrilles', CAMEL], ['tote', CAMEL]], weights: { coastal: 1, clean: 0.2 } },
  { id: 'coastal-cable', fits: W, pieces: [['cable_knit', CREAM], ['jeans', DENIM], ['sandals', TAN], ['bucket_hat', STONE]], weights: { coastal: 1, casual: 0.4 } },
  { id: 'tomboy-waistcoat', fits: W, pieces: [['waistcoat', COAL], ['wide_trousers', COAL], ['loafers', BLACK], ['tie', BLACK]], weights: { tomboy_chic: 1, dark_academia: 0.4 } },
  { id: 'tomboy-blazer', fits: W, pieces: [['db_blazer', GREY], ['oversize_tee', WHITE], ['baggy_jeans', DENIM], ['oxfords', BLACK]], weights: { tomboy_chic: 1, stockholm: 0.4 } },
  { id: 'boho-fringe', fits: W, pieces: [['suede_fringe', TAN], ['camisole', CREAM], ['flared_jeans', DENIM], ['slouch_boots', TAN], ['wide_belt', BROWN]], weights: { boho_chic: 1, downtown: 0.2 } },
  { id: 'boho-ruffle', fits: W, pieces: [['ruffle_dress', CREAM], ['slouch_boots', BROWN], ['crossbody', TAN]], weights: { boho_chic: 1, romantic: 0.4 } },
  { id: 'chic-tweed', fits: W, pieces: [['tweed_jacket', CREAM], ['tshirt', WHITE], ['jeans', INDIGO], ['ballet_flats', BLACK], ['shoulder_bag', BLACK]], weights: { chic: 1, classic: 0.4 } },
  { id: 'chic-pencil', fits: W, pieces: [['turtleneck', BLACK], ['pencil_skirt', GREY], ['kitten_heels', BLACK], ['silk_scarf', CREAM]], weights: { chic: 1, frugal_chic: 0.2 } },
  { id: 'mob-fur', fits: W, pieces: [['fur_coat', BROWN], ['mini_dress', BLACK], ['knee_boots', BLACK], ['sunglasses', BLACK]], weights: { mob_wife: 1 } },
  { id: 'mob-leather', fits: W, pieces: [['fur_coat', BLACK], ['bodysuit', BLACK], ['slim_jeans', BLACK], ['heels', BLACK], ['earrings', CAMEL]], weights: { mob_wife: 1, downtown: 0.3 } },
  { id: 'frugal-trench', fits: W, pieces: [['trench', CAMEL], ['tshirt', WHITE], ['jeans', DENIM], ['ballet_flats', BLACK], ['tote', CREAM]], weights: { frugal_chic: 1, chic: 0.4 } },
  { id: 'frugal-shirt', fits: W, pieces: [['shirt', WHITE], ['skirt', BLACK], ['ballet_flats', BLACK], ['belt', BLACK]], weights: { frugal_chic: 1, clean: 0.4 } },
  { id: 'romantic-slip', fits: W, pieces: [['cardigan', CREAM], ['slip_dress', STONE], ['ballet_flats', CREAM], ['headband', CREAM]], weights: { romantic: 1, coastal: 0.4 } },
  { id: 'romantic-ruffle', fits: W, pieces: [['ruffle_blouse', WHITE], ['pleated_skirt', STONE], ['kitten_heels', CREAM]], weights: { romantic: 1, chic: 0.2 } },
  { id: 'academia-vest', fits: W, pieces: [['sweater_vest', BROWN], ['pleated_skirt', COAL], ['oxfords', BROWN], ['beret', BROWN]], weights: { dark_academia: 1, frugal_chic: 0.2 } },
  { id: 'academia-tweed', fits: W, pieces: [['tweed_jacket', BROWN], ['turtleneck', BLACK], ['pleated_trousers', BROWN], ['oxfords', BLACK], ['messenger_bag', TAN]], weights: { dark_academia: 1, old_money: 0.4 } },
];

/** The basic types that only belong in the women's section (same list as the server's MENSWEAR_BLOCK). */
export const WOMENSWEAR_ONLY = ['dress', 'skirt', 'heels', 'blouse', 'necklace'];
export const womensOnly = (type: string) => WOMENSWEAR_ONLY.includes(basic(type)) || WOMENSWEAR_EXTRA.includes(type);
/** The types offered for a wardrobe piece in one place of the outfit. The men's section doesn't list women's clothes (a necklace is
 *  worn by everyone); `lead`, the type read from the photo or saved with the piece, is always there and comes first. */
export function wardrobeTypes(place: Slot, fit: Fit, lead: string | null): string[] {
  const all = Object.keys(GARMENT_SLOTS).filter((g) => GARMENT_SLOTS[g] === place && g !== lead && (fit !== 'menswear' || g === 'necklace' || !womensOnly(g)));
  return lead && GARMENT_SLOTS[lead] === place ? [lead, ...all] : all;
}

/** The photo of a card in one section (a key of lookPhotos.ts). */
export const photoKey = (id: string, fit: Fit) => `${fit === 'menswear' ? 'm' : 'w'}-${id}`;

/**
 * The look that stands for a style outside the quiz: its first card in that section. Without a chosen section (older
 * accounts, the first screens) the styles take turns between the two. With one chosen, the other section's model is
 * never shown.
 */
export function styleLook(style: Style, fit: Fit, styles: Style[]): string | null {
  const turn: Fit = styles.indexOf(style) % 2 ? 'menswear' : 'womenswear';
  const sections: Fit[] = fit !== 'unisex' ? [fit] : [turn, turn === 'menswear' ? 'womenswear' : 'menswear'];
  for (const section of sections) {
    const card = CARDS.find((c) => c.fits.includes(section) && c.weights[style] === 1);
    if (card) return photoKey(card.id, section);
  }
  return null;
}

type Preview = Partial<Record<Style, { garments: string[]; colors: string[] }>>;

/** The cards of one section. A style without cards of its own yet is shown by its preview picture. */
export function cardsFor(fit: Fit, styles: Style[], preview: Preview = {}): QuizCard[] {
  const cards = CARDS.filter((c) => c.fits.includes(fit));
  const missing = styles.filter((s) => preview[s] && !cards.some((c) => (c.weights[s] ?? 0) >= SHOWS));
  return [
    ...cards,
    ...missing.map((s) => ({
      id: `preview-${s}`,
      fits: [fit],
      pieces: preview[s]!.garments.map((g, i): [string, string] => [g, preview[s]!.colors[i]]).filter(([g]) => fit === 'womenswear' || !womensOnly(g)),
      weights: { [s]: 1 } as Weights,
    })),
  ];
}

const of = (c: QuizCard, s: Style) => c.weights[s] ?? 0;
const best = <T,>(list: T[], value: (x: T) => number): T | undefined => {
  let top: T | undefined;
  let max = -Infinity;
  for (const x of list) {
    const v = value(x);
    if (v > max) [top, max] = [x, v];
  }
  return top;
};

/** Sum of answer × weight for every style. */
export function scores(answers: Answered[], styles: Style[]): Record<Style, number> {
  const out = Object.fromEntries(styles.map((s) => [s, 0])) as Record<Style, number>;
  for (const { card, answer } of answers) for (const s of styles) out[s] += POINTS[answer] * of(card, s);
  return out;
}

/** Styles from the strongest down; equal ones keep the order of `styles`. */
export function ranking(answers: Answered[], styles: Style[]): Style[] {
  const sum = scores(answers, styles);
  return [...styles].sort((a, b) => sum[b] - sum[a]);
}

/** How well a card tells these styles apart: 0 when it says the same about all of them. */
export function separation(card: QuizCard, styles: Style[]): number {
  let sum = 0;
  styles.forEach((a, i) => styles.slice(i + 1).forEach((b) => (sum += Math.abs(of(card, a) - of(card, b)))));
  return sum;
}

/** The card to show next, or null at the end. Depends only on the answers so far, so undo shows the same card again. */
export function nextCard(answers: Answered[], cards: QuizCard[], styles: Style[]): QuizCard | null {
  if (answers.length >= QUIZ_LENGTH) return null;
  const used = new Set(answers.map((a) => a.card.id));
  const left = cards.filter((c) => !used.has(c.id));
  if (!left.length) return null;
  const shown = (s: Style) => answers.filter((a) => of(a.card, s) >= SHOWS).length;
  // styles seen least so far come first
  const fresh = (c: QuizCard) => styles.reduce((sum, s) => sum + (of(c, s) >= SHOWS ? of(c, s) / (1 + 10 * shown(s)) : 0), 0);
  if (answers.length < OPENING) return best(left, fresh) ?? null;
  const top = ranking(answers, styles).slice(0, TOP);
  // a leading style known only from a card of another style gets a card of its own first
  const sum = scores(answers, styles);
  const unseen = top.find((s) => sum[s] > 0 && !answers.some((a) => of(a.card, s) === 1));
  const own = unseen && left.find((c) => of(c, unseen) === 1);
  if (own) return own;
  return best(left, (c) => separation(c, top) + fresh(c) / 10) ?? null;
}

/** 0–1 for every style, the strongest = 1. Nothing they would wear: casual. */
export function toWeights(answers: Answered[], styles: Style[]): Weights {
  const sum = scores(answers, styles);
  const max = Math.max(...styles.map((s) => sum[s]));
  if (max <= 0) return Object.fromEntries(styles.map((s) => [s, s === 'casual' ? 1 : 0]));
  return Object.fromEntries(styles.map((s) => [s, Math.round(Math.max(0, sum[s] / max) * 100) / 100]));
}

/** The strongest styles (at most three, at least one). */
export function topStyles(weights: Weights, styles: Style[]): Style[] {
  const list = styles.filter((s) => (weights[s] ?? 0) > 0).sort((a, b) => (weights[b] ?? 0) - (weights[a] ?? 0));
  return list.length ? list.slice(0, TOP) : ['casual'];
}

/** Whole percentages of the chosen styles; they always add up to 100. */
export function percentages(weights: Weights, chosen: Style[]): { style: Style; percent: number }[] {
  const total = chosen.reduce((sum, s) => sum + (weights[s] ?? 0), 0);
  const exact = chosen.map((style) => (total ? (100 * (weights[style] ?? 0)) / total : 100 / chosen.length));
  const out = chosen.map((style, i) => ({ style, percent: Math.floor(exact[i]) }));
  const missing = 100 - out.reduce((sum, x) => sum + x.percent, 0);
  // the largest remainders get the missing points
  [...exact.keys()].sort((a, b) => (exact[b] % 1) - (exact[a] % 1)).slice(0, missing).forEach((i) => out[i].percent++);
  return out;
}

/** The weights after choosing styles by hand: the chosen ones lead in that order, the others stay below them. */
export function withStyles(weights: Weights, chosen: Style[], styles: Style[]): Weights {
  const out: Weights = {};
  let last = 1;
  chosen.forEach((s, i) => {
    const had = weights[s] ?? 0;
    last = Math.min(last, i === 0 ? 1 : Math.max(had, 0.3));
    out[s] = last;
  });
  for (const s of styles) if (!chosen.includes(s)) out[s] = Math.min(weights[s] ?? 0, Math.round(last * 50) / 100);
  return out;
}

/** After the section changed: styles only the other one has go (casual when none is left). `offered`: the section's styles. */
export function inSection<P extends { style: Style; styles: Style[]; styleWeights: Weights | null }>(profile: P, offered: Style[], styles: Style[]): P {
  if (profile.styles.every((s) => offered.includes(s))) return profile;
  const left = profile.styles.filter((s) => offered.includes(s));
  const kept: Style[] = left.length ? left : ['casual'];
  return { ...profile, styles: kept, style: kept[0], styleWeights: profile.styleWeights && withStyles(profile.styleWeights, kept, styles) };
}
