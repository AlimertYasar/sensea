// The detailed garment types added to the 32 basic ones. Twin of backend/app/garment_types.py.
import type { Slot } from './types';

/**
 * True once every type below has its photo (garmentPhotos.ts) and every new style its model photos (lookPhotos.ts).
 * Until then the app offers only the basic types and the first six styles, and tells the server so (`all_types`).
 */
export const ALL_TYPES: boolean = process.env.EXPO_PUBLIC_ALL_TYPES === '1'; // '1' only to try it out locally

/** type: [the basic type it belongs to, its place in the outfit] */
export const MORE_TYPES: Record<string, [string, Slot]> = {
  // ---- top
  oversize_tee: ['tshirt', 'top'],
  crop_tee: ['tshirt', 'top'],
  turtleneck: ['knit', 'top'],
  vneck_knit: ['knit', 'top'],
  sweater_vest: ['knit', 'top'],
  cable_knit: ['knit', 'top'],
  sweatshirt: ['hoodie', 'top'],
  half_zip: ['knit', 'top'],
  zip_hoodie: ['hoodie', 'top'],
  camp_shirt: ['shirt', 'top'],
  denim_shirt: ['shirt', 'top'],
  linen_shirt: ['shirt', 'top'],
  henley: ['longsleeve', 'top'],
  waistcoat: ['shirt', 'top'],
  jersey: ['tshirt', 'top'],
  camisole: ['blouse', 'top'],
  lace_cami: ['blouse', 'top'],
  bodysuit: ['blouse', 'top'],
  off_shoulder: ['blouse', 'top'],
  ruffle_blouse: ['blouse', 'top'],
  peplum_top: ['blouse', 'top'],
  // ---- outer
  trench: ['coat', 'outer'],
  peacoat: ['coat', 'outer'],
  fur_coat: ['coat', 'outer'],
  denim_jacket: ['jacket', 'outer'],
  leather_jacket: ['jacket', 'outer'],
  bomber: ['jacket', 'outer'],
  raincoat: ['jacket', 'outer'],
  gilet: ['jacket', 'outer'],
  suede_fringe: ['jacket', 'outer'],
  varsity: ['jacket', 'outer'],
  track_jacket: ['jacket', 'outer'],
  work_jacket: ['jacket', 'outer'],
  db_blazer: ['blazer', 'outer'],
  tweed_jacket: ['blazer', 'outer'],
  parka: ['puffer', 'outer'],
  long_puffer: ['puffer', 'outer'],
  // ---- bottom
  wide_trousers: ['trousers', 'bottom'],
  pleated_trousers: ['trousers', 'bottom'],
  chinos: ['trousers', 'bottom'],
  linen_pants: ['trousers', 'bottom'],
  cargo: ['joggers', 'bottom'],
  wide_joggers: ['joggers', 'bottom'],
  leggings: ['joggers', 'bottom'],
  slim_jeans: ['jeans', 'bottom'],
  baggy_jeans: ['jeans', 'bottom'],
  flared_jeans: ['jeans', 'bottom'],
  denim_shorts: ['shorts', 'bottom'],
  tailored_shorts: ['shorts', 'bottom'],
  long_denim_shorts: ['shorts', 'bottom'],
  mini_skirt: ['skirt', 'bottom'],
  pleated_skirt: ['skirt', 'bottom'],
  pencil_skirt: ['skirt', 'bottom'],
  denim_skirt: ['skirt', 'bottom'],
  maxi_skirt: ['skirt', 'bottom'],
  ruffle_skirt: ['skirt', 'bottom'],
  // ---- one_piece
  mini_dress: ['dress', 'one_piece'],
  maxi_dress: ['dress', 'one_piece'],
  shirt_dress: ['dress', 'one_piece'],
  knit_dress: ['dress', 'one_piece'],
  slip_dress: ['dress', 'one_piece'],
  ruffle_dress: ['dress', 'one_piece'],
  jumpsuit: ['dress', 'one_piece'],
  overalls: ['dress', 'one_piece'],
  // ---- shoes
  high_tops: ['sneakers', 'shoes'],
  chunky_sneakers: ['sneakers', 'shoes'],
  runners: ['sneakers', 'shoes'],
  chelsea: ['boots', 'shoes'],
  work_boots: ['boots', 'shoes'],
  knee_boots: ['boots', 'shoes'],
  slouch_boots: ['boots', 'shoes'],
  oxfords: ['loafers', 'shoes'],
  ballet_flats: ['loafers', 'shoes'],
  block_heels: ['heels', 'shoes'],
  kitten_heels: ['heels', 'shoes'],
  platforms: ['heels', 'shoes'],
  mules: ['sandals', 'shoes'],
  espadrilles: ['sandals', 'shoes'],
  slides: ['sandals', 'shoes'],
  thong_sandals: ['sandals', 'shoes'],
  // ---- accessory
  tote: ['bag', 'accessory'],
  crossbody: ['bag', 'accessory'],
  shoulder_bag: ['bag', 'accessory'],
  messenger_bag: ['bag', 'accessory'],
  backpack: ['bag', 'accessory'],
  clutch: ['bag', 'accessory'],
  bucket_hat: ['cap', 'accessory'],
  headband: ['cap', 'accessory'],
  beret: ['beanie', 'accessory'],
  silk_scarf: ['scarf', 'accessory'],
  gloves: ['scarf', 'accessory'],
  tie: ['belt', 'accessory'],
  wide_belt: ['belt', 'accessory'],
  tights: ['belt', 'accessory'],
  bracelet: ['watch', 'accessory'],
  ring: ['watch', 'accessory'],
  earrings: ['necklace', 'accessory'],
  eyeglasses: ['sunglasses', 'accessory'],
};

/** Women's section only, although their basic type is worn by everyone. */
export const WOMENSWEAR_EXTRA = [
  'ballet_flats', 'beret', 'clutch', 'crop_tee', 'fur_coat', 'headband', 'knee_boots',
  'leggings', 'mules', 'slouch_boots', 'tights', 'tweed_jacket', 'wide_belt',
];

/** The basic type a detailed one belongs to; anything else stays as it is. */
export const basic = (type: string) => MORE_TYPES[type]?.[0] ?? type;
