import { API_URL, DEV_TIER } from './api';
import { useStore } from './store';

// Anonymous product analytics (our own backend counters): only event names, never text, photos or identities.

export type EventName =
  | 'app_open' | 'onboarding_done' | 'recommend' | 'result_view' | 'outfit_like' | 'outfit_dislike' | 'outfit_worn'
  | 'outfit_saved' | 'share_card' | 'render' | 'paywall_view' | 'purchase_start' | 'purchase_done' | 'wardrobe_add'
  | 'prefs_changed' | 'error' | 'swap' | 'reminder_on' | 'weekly_view' | 'anchor_outfit'
  | 'signup' | 'login' | 'account_deleted' | 'invite_share' | 'invite_link'
  | 'entries_deleted'
  | 'content_report'
  | 'ai_allowed' | 'ai_refused' | 'ai_withdrawn' | 'data_export'
  | 'discover_view' | 'discover_filter' | 'share_open' // the other Discover counters are kept by the server
  | 'ask_friends'
  | 'points_view' | 'points_ask' | 'points_pack'
  | 'challenge_done' | 'capsule_view' | 'report_view'
  | 'tryon_view' | 'tryon_saved' | 'tryon_tuck_change'
  | 'trial_view' | 'trial_outfit' | 'trial_signup' | 'trial_skip'
  | 'taste_start' | 'taste_fit_done' | 'taste_quiz_done' | 'taste_quiz_skip' | 'taste_fitpref_done' | 'taste_avoid_done' | 'taste_done'
  | 'trial_offer_view' | 'trial_offer_select' | 'trial_purchase_start' | 'trial_purchase_done' | 'trial_purchase_cancel'
  | 'trial_purchase_fail' | 'trial_converted' | 'trial_expired';

/** Fire-and-forget anonymous counter: only the event name (and tier, added server-side) is stored. */
export function track(name: EventName) {
  const { installId } = useStore.getState();
  fetch(`${API_URL}/v1/events`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Install-Id': installId,
      ...(process.env.EXPO_PUBLIC_APP_KEY ? { 'X-Sensea-Key': process.env.EXPO_PUBLIC_APP_KEY } : {}),
      ...(DEV_TIER ? { 'X-Dev-Tier': DEV_TIER } : {}),
    },
    body: JSON.stringify({ name }),
  }).catch(() => {});
}
