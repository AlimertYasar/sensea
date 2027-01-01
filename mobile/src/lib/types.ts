export type EmotionKey = 'happy' | 'excited' | 'calm' | 'confident' | 'tired' | 'sad' | 'anxious' | 'angry';
export type Style =
  | 'casual' | 'sporty' | 'old_money' | 'classic' | 'minimal' | 'streetwear'
  | 'clean' | 'stockholm' | 'downtown'
  | 'vintage' | 'starboy' | 'techwear' | 'y2k' | 'elegant'
  | 'coastal' | 'tomboy_chic' | 'boho_chic' | 'chic' | 'mob_wife' | 'frugal_chic' | 'romantic' | 'dark_academia';
export type Fit = 'menswear' | 'womenswear' | 'unisex';
/** Preferred cut; null = no preference. */
export type Cut = 'slim' | 'regular' | 'relaxed';
/** how much an outfit shows, women's section only (neckline, sleeves, length) */
/** asked once after the intro, optional; never a birth date */
export type Coverage = 'covered' | 'balanced' | 'bold';

export interface FitPref {
  top: Cut | null;
  bottom: Cut | null;
}
export type Occasion = 'everyday' | 'work' | 'date' | 'sport' | 'night_out' | 'travel';
export type Locale = 'tr' | 'en';
export type Condition = 'clear' | 'cloudy' | 'rain' | 'snow' | 'fog' | 'storm' | 'wind';
export type Slot = 'top' | 'outer' | 'bottom' | 'one_piece' | 'shoes' | 'accessory';

export interface Weather {
  temp_c: number;
  condition: Condition;
}

/** Prints the app can lay over a garment photo (twin of the server's patterns.py). */
export type Pattern = 'pinstripe' | 'tartan' | 'dots' | 'leopard' | 'argyle' | 'breton';

export interface OutfitItem {
  slot: Slot;
  type: string;
  name: string;
  color_hex: string;
  color_name: string;
  pattern?: Pattern | null; // suggested pieces only; empty = plain
  wardrobe_id?: string | null;
  source?: 'wardrobe' | 'ai' | null; // where the piece comes from (older outfits: derive from wardrobe_id)
  cut?: Cut | null; // how an owned piece fits
}

export interface Outfit {
  title: string;
  vibe: string;
  items: OutfitItem[];
  why: string; // both parts joined (older entries only have this)
  why_colors?: string | null; // why these colours suit the feeling (colour-emotion research)
  why_pieces?: string | null; // why these pieces (weather, occasion, cut, comfort, colour balance)
  tip: string;
}

export type Tier = 'free' | 'premium' | 'plus';
export type Warmth = 'light' | 'medium' | 'warm';

export interface Swatch {
  hex: string;
  name: string;
}

export interface Recommendation {
  id: string;
  source: 'ai' | 'fallback';
  tier?: Tier;
  dominant: EmotionKey;
  intensity: number;
  emotions: { key: EmotionKey; score: number }[];
  mood_summary: string;
  palette: Swatch[];
  lift_palette?: Swatch[];
  color_notes?: string[];
  outfits: Outfit[];
  uses_wardrobe?: boolean;
  wellbeing_concern: boolean;
  /** made without a feeling: `emotions` is empty and `dominant` means nothing (see `hasFeeling`) */
  plain?: boolean;
  /** only the user's own pieces, no suggested one */
  own_only?: boolean;
  /** what an outfit of own pieces goes without, and whether they own none or none that suits */
  gaps?: ClosetGap[];
}

export interface ClosetGap {
  slot: 'shoes' | 'outer';
  why: 'none' | 'weather' | 'occasion';
}

/** Why the user's own pieces can't make an outfit; said by the server before anything is counted. */
export type ClosetWarning =
  | { code: 'WARDROBE_MISSING'; missing: ('top' | 'bottom')[] }
  | { code: 'WARDROBE_UNFIT'; slot: 'top' | 'bottom' | 'one_piece'; why: 'thin' | 'warm' | 'occasion' };

/** Optional age ranges in the profile (counted by the admin panel: admin_ops.AGES). */
export const AGES = ['15-17', '18-24', '25-34', '35-44', '45+'] as const;
export type Age = (typeof AGES)[number];

export type OutfitMode = 'drawing' | 'real' | 'wardrobe';

/** How faithful a piece came out on the model; verdict null = it could not be compared. */
/** A top worn inside or outside the trousers or skirt. */
export type Tuck = 'in' | 'out';

export interface TryonVerdict {
  id: string; // wardrobe id
  verdict: 'ok' | 'minor' | 'wrong' | null;
  note?: string | null; // what differs from the user's photo, in their language
}

export type Season = 'winter' | 'spring' | 'summer' | 'autumn';

export interface Entry {
  id: string;
  createdAt: number;
  text: string;
  occasion: Occasion;
  style: Style;
  weather?: Weather;
  /** the season it was made for instead of the day's weather: picked, or the calendar's without a weather */
  season?: Season;
  seasonPicked?: boolean; // picked by the user, other than the one that suited the day
  rec: Recommendation;
  favorite: number | null; // index of favourited outfit
  renders?: Record<number, string>; // outfit index -> local image uri (Premium)
  pieces?: Record<number, (string | null)[]>; // outfit index -> product shot uri per item (null = own wardrobe photo)
  imageIds?: Record<number, string>; // outfit index -> the server's name for that photo, for a report and the free redo it brings
  feedback?: Record<number, 'like' | 'dislike'>;
  worn?: number | null; // index of the outfit the user actually wore
  wornAt?: number; // when that was marked; missing on older entries, like the two below
  fedAt?: Record<number, number>; // outfit index -> when it was liked or disliked
  sharedAt?: number; // friends were last asked about it
  todayStyle?: Style; // a style chosen for that outfit only ("make again" uses it too)
  anchors?: string[]; // wardrobe pieces the outfit was built around
  anyway?: boolean; // own pieces worn although they don't suit the weather or occasion ("make again" repeats it)
  mode?: OutfitMode; // how it was asked to be shown (realistic modes render a photo)
  /** wardrobe pieces tried on a model: an outfit without a feeling (left out of the journal, see `feelingEntries`) */
  tryon?: {
    pieces: TryonVerdict[];
    open?: boolean; // a shirt hanging open over a T-shirt; missing = buttoned
    tuck?: Tuck; // missing: can't be chosen for these pieces, or saved before it could be
  };
  /**
   * came from Discover: a saved copy, or an outfit they'll wear that day. It has no feeling of the user's
   * (`rec.dominant` is the sharer's).
   */
  discover?: { id: string; kind: 'saved' | 'wear' };
  published?: Record<number, string>; // outfit index -> its id in Discover
  trial?: boolean; // made as a guest before sign-up; moves to the account with the first sync
  asked?: boolean; // the evening "how was it?" question was answered or skipped
  shares?: Record<number, string>;
  sharePhoto?: Record<number, boolean>; // that share carries the model photo // outfit index -> id of the "ask friends" vote page
}

export interface WardrobeItem {
  id: string;
  slot: Slot;
  type: string;
  name: string;
  color_hex: string;
  color_name: string;
  warmth: Warmth;
  cut?: Cut | null; // trousers and everyday tops (CUT_TYPES); empty = not known
  photoUri: string;
  cutoutUri?: string; // background removed (PNG), used on the outfit board
  clear?: boolean; // cutoutUri is known to be transparent (see lib/clearCuts.ts)
  clearTries?: number; // failed attempts to make it so
  cleanUri?: string; // the same picture put aside while the original photo is shown, so going back needs no waiting
  createdAt: number;
}
