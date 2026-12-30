// Outfits of the user's own pieces: what to say when the wardrobe can't make one. Pure logic, tested with `node --test`.
import type { ClosetWarning, Fit, Occasion, Season } from './types';

/** The server's reason together with what was asked for. */
export interface ClosetNotice {
  why: ClosetWarning;
  season?: Season; // set when the outfit was for a season, not for today's weather
  occasion: Occasion;
  fit: Fit;
}

/** The app's texts used here (lib/i18n.ts). */
export interface ClosetTexts {
  closetTitle: Record<'missing' | 'weather' | 'occasion', string>;
  closetMissing: Record<'top' | 'bottom' | 'both' | 'bothMen', string>;
  closetWhat: Record<'top' | 'bottom' | 'one_piece', string>;
  closetUnfit: Record<'thin' | 'warm' | 'occasion', string>;
  closetWeather: string;
  closetSeason: Record<Season, string>;
  closetOccasion: Record<Occasion, string>;
}

/** Which way out is offered besides suggestions: add a piece, another season, or another occasion. */
export type ClosetKind = 'missing' | 'weather' | 'occasion';
export const closetKind = (w: ClosetWarning): ClosetKind => (w.code === 'WARDROBE_MISSING' ? 'missing' : w.why === 'occasion' ? 'occasion' : 'weather');

export function closetText({ why, season, occasion, fit }: ClosetNotice, t: ClosetTexts): { title: string; body: string } {
  const title = t.closetTitle[closetKind(why)];
  if (why.code === 'WARDROBE_MISSING') {
    // the men's section has no dresses
    const key = why.missing.length === 1 ? why.missing[0] : fit === 'menswear' ? 'bothMen' : 'both';
    return { title, body: t.closetMissing[key] };
  }
  const when = why.why === 'occasion' ? t.closetOccasion[occasion] : season ? t.closetSeason[season] : t.closetWeather;
  return { title, body: t.closetUnfit[why.why].replace('{what}', t.closetWhat[why.slot]).replace('{when}', when) };
}
