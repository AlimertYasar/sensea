// Pure layout of an outfit's pieces on a tray: two rows, clothes on the (taller) top row,
// shoes and accessories below. Works for any item with a `slot`.

export type Slotted = { slot: string };

const CLOTHES = ['one_piece', 'top', 'outer', 'bottom'];
const SMALL = ['shoes', 'accessory'];

/** Top row height share; the bottom row gets the rest (1.15fr / 0.85fr). */
export const TOP_ROW = 1.15 / 2;

const rank = (order: string[]) => (a: Slotted, b: Slotted) => order.indexOf(a.slot) - order.indexOf(b.slot);

/**
 * Splits pieces into two rows. `max` caps the number of pieces (cards show four):
 * when clothes have to be dropped, the visible layer (outer) wins over the top under it.
 */
export function trayRows<T extends Slotted>(items: T[], max = 6): [T[], T[]] {
  let clothes = items.filter((i) => CLOTHES.includes(i.slot)).sort(rank(CLOTHES));
  let small = items.filter((i) => SMALL.includes(i.slot)).sort(rank(SMALL));
  const room = Math.min(3, max - Math.min(small.length, max > 4 ? 3 : 2));
  if (clothes.length > room) {
    const outer = clothes.find((i) => i.slot === 'outer');
    const order = outer ? [outer, ...clothes.filter((i) => i !== outer)] : clothes;
    // keep the bottom (or the dress) next to the upper layer
    const lower = order.find((i) => i.slot === 'bottom' || i.slot === 'one_piece');
    const picked = new Set<T>([order[0], ...(lower && lower !== order[0] ? [lower] : []), ...order].slice(0, Math.max(room, 1)));
    clothes = clothes.filter((i) => picked.has(i));
  }
  small = small.slice(0, Math.max(0, Math.min(max > 4 ? 3 : 2, max - clothes.length)));
  // a lone row looks unbalanced: move a piece so both rows hold something
  if (!small.length && clothes.length > 2) small = [clothes.pop() as T];
  if (!clothes.length && small.length > 2) clothes = [small.shift() as T];
  return [clothes, small];
}
