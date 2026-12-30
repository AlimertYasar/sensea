import { GARMENT_SLOTS } from './catalog.ts';
import { fold } from './journal.ts';

// Everyday words for a type that its own name doesn't have ("Triko" is what most people call "kazak"), Turkish and English.
// Folded like the query: lower case, no accents.
const WORDS: Record<string, string> = {
  knit: 'kazak orgu yun sweater pullover jumper', vneck_knit: 'kazak orgu sweater', turtleneck: 'kazak bogazli triko sweater', half_zip: 'triko sweater',
  cable_knit: 'triko orgu', sweater_vest: 'kolsuz yelek triko orgu', cardigan: 'orgu triko', knit_polo: 'kazak orgu', striped_polo: 'triko',
  longsleeve: 'tisort sweatshirt body', tank: 'kolsuz tisort', oversize_tee: 'bol', layered_tee: 'uzun kollu', jersey: 'futbol basketbol mac',
  hoodie: 'sweatshirt sweat', zip_hoodie: 'sweatshirt', sweatshirt: 'svit kapusonsuz', flannel_shirt: 'gomlek ekose kareli', denim_shirt: 'jean', henley: 'uzun kollu',
  waistcoat: 'takim', shirt: 'uzun kollu', bodysuit: 'badi body', camisole: 'askili saten', off_shoulder: 'dusuk omuz straplez',
  coat: 'palto mont', trench: 'pardosu palto', peacoat: 'palto', fur_coat: 'palto mont', puffer: 'kaban', long_puffer: 'kaban', parka: 'mont kaban',
  jacket: 'mont', blazer: 'ceket', db_blazer: 'ceket', leather_jacket: 'mont biker', raincoat: 'mont', windbreaker: 'yagmurluk mont', track_jacket: 'sweatshirt', overshirt: 'oduncu',
  jeans: 'kot pantolon', slim_jeans: 'kot pantolon', baggy_jeans: 'kot pantolon bol', flared_jeans: 'kot pantolon', trousers: 'kumas', joggers: 'pantolon alti',
  wide_joggers: 'pantolon', leggings: 'legging', cargo: 'kargo', denim_shorts: 'jean', long_denim_shorts: 'jean', jersey_shorts: 'sort', athletic_shorts: 'spor',
  denim_skirt: 'jean', denim_mini: 'jean', overalls: 'tulum bahcivan jean', jumpsuit: 'salopet',
  sneakers: 'spor ayakkabi', high_tops: 'spor ayakkabi', chunky_sneakers: 'spor ayakkabi', runners: 'spor sneaker', court_sneakers: 'spor ayakkabi', skate_shoes: 'spor sneaker',
  loafers: 'makosen', suede_loafers: 'makosen', bit_loafers: 'makosen', moccasins: 'loafer', wide_pleated: 'kumas', shawl_cardigan: 'orgu triko sal', oxfords: 'klasik', heels: 'stiletto', chelsea: 'bot', work_boots: 'bot', ballet_flats: 'duz', slides: 'sandalet', mules: 'terlik sabo', shearling_slippers: 'pandufla',
  cap: 'kep', beanie: 'sapka', beret: 'sapka', headband: 'tac', scarf: 'kaskol sal', silk_scarf: 'esarp bandana', watch: 'kol saati', bracelet: 'taki', ring: 'taki', earrings: 'taki',
  necklace: 'taki zincir', sunglasses: 'gunes', tinted_glasses: 'gunes', steel_watch: 'kol saati metal', tights: 'corap', duffel: 'valiz',
};

/** The types whose name, place or everyday words start with every word of the query; those named so come first. */
export function searchTypes(types: string[], query: string, names: Record<string, string>, places: Record<string, string>): string[] {
  const words = fold(query).split(/\s+/).filter(Boolean);
  if (!words.length) return types;
  const starts = (hay: string) => {
    const parts = fold(hay).split(/[\s/-]+/);
    return words.every((w) => parts.some((p) => p.startsWith(w)));
  };
  const named = types.filter((g) => starts(names[g] ?? g));
  const rest = types.filter((g) => !named.includes(g) && starts(`${names[g] ?? g} ${places[GARMENT_SLOTS[g]] ?? ''} ${WORDS[g] ?? ''}`));
  return [...named, ...rest];
}

export type TypeRow = { key: string; title?: string; types?: string[] };

/** The list in rows of `cols` pieces: under a title per place while browsing, in one run of best matches while searching. */
export function typeRows(types: string[], cols: number, searching: boolean): TypeRow[] {
  const rows = (list: string[]) => Array.from({ length: Math.ceil(list.length / cols) }, (_, i) => list.slice(i * cols, (i + 1) * cols)).map((r) => ({ key: r[0], types: r }));
  if (searching) return rows(types);
  const slots = [...new Set(types.map((g) => GARMENT_SLOTS[g]))];
  return slots.flatMap((s) => [{ key: `slot-${s}`, title: s }, ...rows(types.filter((g) => GARMENT_SLOTS[g] === s))]);
}
