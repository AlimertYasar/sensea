// The words of the invite screens, worked out from what the server says (no rule or number is written in the app).
import type { CodeAnswer, InvitedFriend, InviteInfo } from './api';

const CODE = 6;

/** The code in what was pasted: the code alone, an invite link, or the whole message a friend sent. */
export function codeFrom(text: string): string | null {
  const link = /[?&]ref=([a-z0-9]{4,12})/i.exec(text)?.[1];
  const alone = /^[a-z0-9]{4,12}$/i.exec(text.trim())?.[0];
  const said = /(?:kodum|code): ?([A-Z0-9]{6})\b/.exec(text)?.[1];
  return (link ?? alone ?? said)?.toUpperCase() ?? null;
}

export const cleanCode = (typed: string) => typed.replace(/[^a-zA-Z0-9]/g, '').toUpperCase().slice(0, 12);
export const wholeCode = (code: string) => code.length >= CODE;

/** {name} filled in; "1 images" becomes "1 image" (English only, Turkish has no such plural). */
export const plain = (text: string, values: Record<string, string | number>) =>
  text.replace(/\{(\w+)\}/g, (_, k: string) => String(values[k] ?? '')).replace(/\b1 ((?:extra )?(?:image|day|month|invite|point))s\b/g, '1 $1');

export interface InviteTexts {
  inviteHow: string;
  inviteImages: string;
  invitePoints: string;
  inviteMonth: Record<'premium' | 'plus', string>;
  inviteDaysOf: Record<'premium' | 'plus', string>;
  inviteGot: string;
  inviteGotPoints: string;
  inviteOnly: string;
  inviteWhy: Record<NonNullable<InvitedFriend['why']>, string>;
}

/** What an invite brings; the images or points only while they can still be earned. */
export const howText = (t: InviteTexts, i: InviteInfo) =>
  i.offer
    ? `${t.inviteHow} ${i.points ? plain(t.invitePoints, { n: i.points, m: i.image_invites }) : plain(t.inviteImages, { n: i.images, m: i.image_invites })}`
    : t.inviteHow;

export function rewardText(t: InviteTexts, tier: 'premium' | 'plus', i: InviteInfo): string {
  const days = i.goals.find((g) => g.tier === tier)?.days ?? 30;
  return days === 30 ? t.inviteMonth[tier] : plain(t.inviteDaysOf[tier], { d: days });
}

export const friendText = (t: InviteTexts, f: InvitedFriend) =>
  f.counted ? (f.points ? plain(t.inviteGotPoints, { n: f.points }) : f.images ? plain(t.inviteGot, { n: f.images }) : t.inviteOnly) : t.inviteWhy[f.why ?? 'none'];

/** What a friend's code brings the one who types it. */
export const promiseText = (t: { invitePromise: string; invitePromisePoints: string }, a: CodeAnswer): string | null =>
  a.points ? plain(t.invitePromisePoints, { n: a.points, m: a.invites }) : a.images ? plain(t.invitePromise, { n: a.images, m: a.invites }) : null;
