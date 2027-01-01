import * as Haptics from 'expo-haptics';
import { useState } from 'react';
import { Platform } from 'react-native';

import { wardrobeOpen } from './access';
import { ApiError, type ApiErrorCode, recommend } from './api';
import type { ClosetNotice } from './closet';
import { useLocale, useT } from './i18n';
import { useStore } from './store';
import type { Entry, Occasion, OutfitMode, Season, Style } from './types';
import { reportError, track } from './monitoring';
import { buildPrefs, recentOutfits, styleRequest } from './prefs';
import { dayFor } from './season';
import { outfitWeather } from './weather';
import { wardrobePayload } from './wear';

/** Calls the API, stores the result as a journal entry and returns its id. */
export function useGenerate() {
  const t = useT();
  const locale = useLocale();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [errorCode, setErrorCode] = useState<ApiErrorCode | null>(null);
  const [warning, setWarning] = useState<ClosetNotice | null>(null);

  async function generate(
    text: string,
    occasion: Occasion,
    styleOverride?: Style | null,
    anchorIds?: string[],
    mode: OutfitMode = 'drawing',
    /** a season picked by the user; empty = today's weather */
    season?: Season | null,
    /** they chose another season than the one that suits today ("make again" repeats what the first one was) */
    seasonPicked = !!season,
    /** wardrobe mode: no suggested piece (`only`), and wear what doesn't suit the day too (`anyway`) */
    own: { only?: boolean; anyway?: boolean } = {},
  ): Promise<string | null> {
    const state = useStore.getState();
    const { profile, installId, addEntry, wardrobe, entries, pointsOn } = state;
    const mine = wardrobeOpen(state);
    const clean = text.trim();
    const anchors = mine ? (anchorIds ?? []).filter((a) => wardrobe.some((w) => w.id === a)) : [];
    // wardrobe mode: always send the wardrobe (even an empty one); the server uses what fits and suggests the rest
    const sendWardrobe = mine && (anchors.length > 0 || mode === 'wardrobe');
    const ownOnly = sendWardrobe && !!own.only;
    // the feeling is optional only when the outfit comes from the wardrobe
    if (!clean && !sendWardrobe) {
      setError(t.emptyText);
      return null;
    }
    setLoading(true);
    setError(null);
    setErrorCode(null);
    setWarning(null);
    let day: ReturnType<typeof dayFor> = {};
    try {
      // location is asked on the first outfit; a refusal never blocks it
      day = dayFor(season, season ? null : await outfitWeather(), new Date());
      const rec = await recommend(
        {
          text: clean,
          ...styleRequest(profile, styleOverride),
          fit: profile.fit,
          occasion,
          locale,
          ...day,
          prefs: buildPrefs(entries, profile),
          recent: recentOutfits(entries),
          ...(sendWardrobe ? { wardrobe: wardrobePayload(wardrobe, entries, anchors) } : {}),
          ...(anchors.length ? { anchor_ids: anchors } : {}),
          ...(ownOnly ? { own_only: true, ...(own.anyway ? { anyway: true } : {}) } : {}),
        },
        installId,
      );
      const entry: Entry = {
        id: rec.id || Math.random().toString(36).slice(2),
        createdAt: Date.now(),
        text: clean,
        occasion,
        style: styleOverride ?? profile.style,
        ...day,
        ...(seasonPicked ? { seasonPicked } : {}),
        rec,
        favorite: null,
        mode,
        ...(styleOverride ? { todayStyle: styleOverride } : {}),
        ...(anchors.length ? { anchors } : {}),
        ...(ownOnly && own.anyway ? { anyway: true } : {}),
      };
      addEntry(entry);
      track(anchors.length ? 'anchor_outfit' : 'recommend');
      if (Platform.OS !== 'web') Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      return entry.id;
    } catch (e) {
      const code: ApiErrorCode = e instanceof ApiError ? e.code : 'server';
      if (e instanceof ApiError && e.closet) {
        setWarning({ why: e.closet, season: day.season, occasion, fit: profile.fit });
        return null;
      }
      setErrorCode(code);
      if (code === 'server') reportError(e);
      setError(
        code === 'network' ? t.errNetwork
        : code === 'rate' ? t.errRate
        : code === 'daily' ? (pointsOn ? t.errDayMonth : t.errDaily)
        : code === 'month' ? t.errMonth
        : code === 'AI_CONSENT_REQUIRED' ? t.aiWhy.outfit
        : t.errGeneric,
      );
      return null;
    } finally {
      setLoading(false);
    }
  }

  return { generate, loading, error, errorCode, setError, warning, setWarning };
}
