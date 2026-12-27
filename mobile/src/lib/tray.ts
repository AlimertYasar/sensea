// Pure layout of an outfit's pieces on a tray. Every kind of piece has its own seat (the owner's order):
// outerwear top left, top (or dress) beside it, bottom at the lower left, shoes at the lower right.

export type Slotted = { slot: string };

/** Pieces sharing one seat: `main` fills it, `extras` (accessories) sit small above it. */
export type Seat<T> = { main: T; extras: T[] };

const ORDER = ['outer', 'top', 'one_piece', 'bottom', 'shoes', 'accessory'];

/** The order pieces are listed in, same as on the tray. */
export function wornOrder<T extends Slotted>(items: T[]): T[] {
  const rank = (i: T) => (ORDER.includes(i.slot) ? ORDER.indexOf(i.slot) : ORDER.length);
  return [...items].sort((a, b) => rank(a) - rank(b));
}

/** The colours an outfit is made of, from the top down, each one once. (The feeling's palette holds colours no piece wears.) */
export function outfitColours<T extends Slotted & { color_hex: string; color_name: string }>(items: T[], max = 5) {
  const out: { hex: string; name: string }[] = [];
  for (const i of wornOrder(items)) {
    const same = (c: { hex: string; name: string }) => c.hex.toUpperCase() === i.color_hex.toUpperCase() || c.name === i.color_name;
    if (!out.some(same)) out.push({ hex: i.color_hex, name: i.color_name });
  }
  return out.slice(0, max);
}

/**
 * Two rows of seats. Accessories first fill a seat the outfit leaves empty (no outerwear, a dress without a
 * bottom, no shoes); the rest sit above the shoes. `max` caps the number of pieces (cards show four).
 */
export function traySeats<T extends Slotted>(items: T[], max = 6): [Seat<T>[], Seat<T>[]] {
  const sorted = wornOrder(items).slice(0, max);
  const of = (...slots: string[]) => sorted.filter((i) => slots.includes(i.slot));
  const upper = of('outer', 'top', 'one_piece');
  const lower = of('bottom');
  const shoes = of('shoes');
  const spare = sorted.filter((i) => !upper.includes(i) && !lower.includes(i) && !shoes.includes(i));
  if (!lower.length && spare.length) lower.push(spare.shift() as T);
  if (!shoes.length && spare.length) shoes.push(spare.shift() as T);
  if (upper.length < 2 && spare.length) upper.push(spare.shift() as T);
  const seat = (main: T): Seat<T> => ({ main, extras: [] });
  const rows: [Seat<T>[], Seat<T>[]] = [upper.map(seat), [...lower, ...shoes].map(seat)];
  if (spare.length) (rows[1].at(-1) ?? rows[0].at(-1))?.extras.push(...spare);
  return rows;
}
