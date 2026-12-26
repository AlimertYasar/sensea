import { ALL_TYPES, MORE_TYPES } from './garmentTypes.ts';
import type { EmotionKey, Fit, Occasion, Slot, Style } from './types';

export const EMOTIONS: EmotionKey[] = ['happy', 'excited', 'calm', 'confident', 'tired', 'sad', 'anxious', 'angry'];

// Emotion -> signature colour, from cross-cultural colour–emotion associations
// (Jonauskaite et al., 2020): joy-yellow, amusement-orange, relief-white/light,
// sadness-grey, fear-black/dark, anger-red. Pride has no universal colour, so a dark
// saturated tone (dominance; Valdez & Mehrabian, 1994) is used. Saturation follows
// arousal, lightness follows valence (Wilms & Oberfeld, 2018).
export const EMOTION_COLOR: Record<EmotionKey, string> = {
  happy: '#FFC93C',
  excited: '#FF7A2F',
  calm: '#A9D3E6',
  confident: '#4F46E5',
  tired: '#A39FB0',
  sad: '#6B7690',
  anxious: '#5A5470',
  angry: '#E03131',
};

export const BASIC_SLOTS: Record<string, Slot> = {
  tshirt: 'top', longsleeve: 'top', shirt: 'top', polo: 'top', blouse: 'top', tank: 'top', knit: 'top', hoodie: 'top',
  cardigan: 'outer', jacket: 'outer', blazer: 'outer', coat: 'outer', puffer: 'outer',
  jeans: 'bottom', trousers: 'bottom', shorts: 'bottom', skirt: 'bottom', joggers: 'bottom',
  dress: 'one_piece',
  sneakers: 'shoes', boots: 'shoes', loafers: 'shoes', heels: 'shoes', sandals: 'shoes',
  bag: 'accessory', cap: 'accessory', beanie: 'accessory', scarf: 'accessory', watch: 'accessory',
  sunglasses: 'accessory', belt: 'accessory', necklace: 'accessory',
};
const ALL_SLOTS: Record<string, Slot> = { ...BASIC_SLOTS, ...Object.fromEntries(Object.entries(MORE_TYPES).map(([t, [, slot]]) => [t, slot])) };
/** The types the app offers. */
export const GARMENT_SLOTS = ALL_TYPES ? ALL_SLOTS : BASIC_SLOTS;

/** Types whose cut is kept with a wardrobe piece. Twin of CUT_TYPES on the server (catalog.py). */
export const CUT_TYPES = new Set([
  'jeans', 'trousers', 'joggers', 'tshirt', 'longsleeve', 'shirt', 'hoodie', 'knit',
  'pleated_trousers', 'chinos', 'linen_pants', 'cargo', 'turtleneck', 'vneck_knit', 'cable_knit', 'sweatshirt',
  'half_zip', 'zip_hoodie', 'denim_shirt', 'linen_shirt', 'henley',
]);

const FIRST_STYLES: Style[] = ['casual', 'sporty', 'old_money', 'classic', 'minimal', 'streetwear'];
const NEW_STYLES: Style[] = [
  'clean', 'stockholm', 'downtown',
  'vintage', 'starboy', 'techwear', 'y2k', 'elegant',
  'coastal', 'tomboy_chic', 'boho_chic', 'chic', 'mob_wife', 'frugal_chic', 'romantic', 'dark_academia',
];
export const STYLES: Style[] = ALL_TYPES ? [...FIRST_STYLES, ...NEW_STYLES] : FIRST_STYLES;
/** Styles only one section offers; every other style is in both. Twin of MENSWEAR_STYLES / WOMENSWEAR_STYLES on the server. */
const MENSWEAR_STYLES: Style[] = ['vintage', 'starboy', 'techwear', 'y2k', 'elegant'];
const WOMENSWEAR_STYLES: Style[] = ['coastal', 'tomboy_chic', 'boho_chic', 'chic', 'mob_wife', 'frugal_chic', 'romantic', 'dark_academia'];
/** The styles of a section, plus any already chosen (`keep`) before the section changed. */
export const stylesFor = (fit: Fit, keep: Style[] = []): Style[] => {
  const hidden = fit === 'menswear' ? WOMENSWEAR_STYLES : fit === 'womenswear' ? MENSWEAR_STYLES : [];
  return STYLES.filter((s) => !hidden.includes(s) || keep.includes(s));
};
/** The sections people choose from. 'unisex' stays a valid value: nothing chosen yet, or an older account. */
export const FITS: Fit[] = ['womenswear', 'menswear'];
export const OCCASIONS: Occasion[] = ['everyday', 'work', 'date', 'sport', 'night_out', 'travel'];

// Signature garment + palette shown on each style card
export const STYLE_PREVIEW: Record<Style, { garments: string[]; colors: string[] }> = {
  casual: { garments: ['tshirt', 'jeans', 'sneakers'], colors: ['#F2E8D5', '#5A7BA6', '#FFFFFF'] },
  sporty: { garments: ['hoodie', 'joggers', 'sneakers'], colors: ['#3F4A5A', '#20242C', '#E9F0F5'] },
  old_money: { garments: ['polo', 'trousers', 'loafers'], colors: ['#F3EDE2', '#C9B79C', '#7A4E2D'] },
  classic: { garments: ['blazer', 'trousers', 'loafers'], colors: ['#24304A', '#5C6370', '#2B1D14'] },
  minimal: { garments: ['tshirt', 'trousers', 'sneakers'], colors: ['#EDEDED', '#1F1F1F', '#F7F7F7'] },
  streetwear: { garments: ['hoodie', 'joggers', 'cap'], colors: ['#E85D3A', '#4B4F3A', '#141414'] },
  clean: { garments: ['tshirt', 'trousers', 'sneakers'], colors: ['#F3F1EC', '#B9B2A5', '#F7F7F7'] },
  stockholm: { garments: ['coat', 'jeans', 'sneakers'], colors: ['#3A3D42', '#5E7C9F', '#E9E5DC'] },
  downtown: { garments: ['leather_jacket', 'jeans', 'chelsea'], colors: ['#1B1B1E', '#5C6370', '#1B1B1E'] },
  vintage: { garments: ['camp_shirt', 'jeans', 'loafers'], colors: ['#E9DFCB', '#5E7C9F', '#4A3224'] },
  starboy: { garments: ['varsity', 'baggy_jeans', 'chunky_sneakers'], colors: ['#1B1B1E', '#3A3D42', '#F3F1EC'] },
  techwear: { garments: ['raincoat', 'cargo', 'runners'], colors: ['#1B1B1E', '#3A3D42', '#1B1B1E'] },
  y2k: { garments: ['jersey', 'long_denim_shorts', 'chunky_sneakers'], colors: ['#8C8F94', '#5E7C9F', '#F3F1EC'] },
  elegant: { garments: ['db_blazer', 'pleated_trousers', 'oxfords'], colors: ['#222C44', '#8C8F94', '#1B1B1E'] },
  coastal: { garments: ['linen_shirt', 'linen_pants', 'espadrilles'], colors: ['#F3F1EC', '#E9DFCB', '#B8946A'] },
  tomboy_chic: { garments: ['waistcoat', 'wide_trousers', 'loafers'], colors: ['#3A3D42', '#3A3D42', '#1B1B1E'] },
  boho_chic: { garments: ['suede_fringe', 'ruffle_skirt', 'slouch_boots'], colors: ['#8A5A36', '#E9DFCB', '#8A5A36'] },
  chic: { garments: ['tweed_jacket', 'jeans', 'ballet_flats'], colors: ['#E9DFCB', '#2E3F5C', '#1B1B1E'] },
  mob_wife: { garments: ['fur_coat', 'slim_jeans', 'knee_boots'], colors: ['#4A3224', '#1B1B1E', '#1B1B1E'] },
  frugal_chic: { garments: ['trench', 'jeans', 'ballet_flats'], colors: ['#B8946A', '#5E7C9F', '#1B1B1E'] },
  romantic: { garments: ['ruffle_blouse', 'pleated_skirt', 'ballet_flats'], colors: ['#F3F1EC', '#E9DFCB', '#B9B2A5'] },
  dark_academia: { garments: ['tweed_jacket', 'pleated_skirt', 'oxfords'], colors: ['#4A3224', '#3A3D42', '#4A3224'] },
};
