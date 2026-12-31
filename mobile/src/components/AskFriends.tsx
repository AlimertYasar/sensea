import { useEffect, useState } from 'react';
import type React from 'react';
import { Animated, Easing, Platform, Share, StyleSheet, View } from 'react-native';

import { useReducedMotion } from 'react-native-reanimated';

import { Button, Txt, useLargeText } from '@/components/ui';
import { API_URL, ApiError, createShare, shareVotes } from '@/lib/api';
import { EMOTION_COLOR } from '@/lib/catalog';
import { resizeToBase64 } from '@/lib/media';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { hasFeeling } from '@/lib/journal';
import { track } from '@/lib/monitoring';
import { useStore } from '@/lib/store';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import type { Entry, Outfit } from '@/lib/types';

/** "Ask your friends": a link where friends vote 👍/👎 on this outfit without signing in. */
export function AskFriends({
  entry,
  outfit,
  index,
  photo,
  lead,
}: {
  entry: Entry;
  outfit: Outfit;
  index: number;
  photo?: string;
  /** another action shown first in the same row ("Bunu giydim") */
  lead?: React.ReactNode;
}) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const name = useStore((s) => s.profile.name);
  const setShareId = useStore((s) => s.setShareId);
  const [gone, setGone] = useState<string | null>(null); // that page has expired (kept 30 days)
  const shared = entry.shares?.[index];
  const sid = shared === gone ? undefined : shared;
  const [busy, setBusy] = useState(false);
  const [votes, setVotes] = useState<{ up: number; down: number } | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [refused, setRefused] = useState(false); // the page can't show this name
  const large = useLargeText();

  useEffect(() => {
    let live = true;
    if (sid)
      shareVotes(sid)
        .then((v) => live && setVotes(v))
        .catch((e) => live && e instanceof ApiError && e.code === 'gone' && setGone(sid));
    return () => {
      live = false;
    };
  }, [sid]);

  const send = async (url: string) => {
    const message = fmt(t.askFriendsMessage, { title: outfit.title, url });
    if (Platform.OS === 'web') {
      const nav = globalThis.navigator as Navigator | undefined;
      if (nav?.share) await nav.share({ text: message }).catch(() => {});
      else {
        try {
          await nav?.clipboard?.writeText(url);
          setMsg(t.copied);
        } catch {
          setMsg(url);
        }
      }
    } else await Share.share({ message }).catch(() => {});
  };

  const ask = async (anonymous = false) => {
    if (busy) return;
    setBusy(true);
    setRefused(false);
    setMsg(null);
    try {
      let id = sid;
      // a new link when there is none yet, or when a photo was made after the last one
      if (!id || (photo && !entry.sharePhoto?.[index])) {
        let image: string | undefined;
        if (photo) {
          try {
            image = `data:image/jpeg;base64,${(await resizeToBase64(photo, 720, 0.8)).base64}`;
          } catch {}
        }
        const r = await createShare({
          image,
          title: outfit.title,
          // without a feeling the page has no mood line
          emotion: hasFeeling(entry) ? t.emotion[entry.rec.dominant] : '',
          color: hasFeeling(entry) ? EMOTION_COLOR[entry.rec.dominant] : outfit.items[0].color_hex,
          items: outfit.items.map((i) => ({ name: i.name.slice(0, 60), color_hex: i.color_hex })),
          name: name || '',
          named: !!name && !anonymous,
          locale,
        });
        id = r.id;
        setShareId(entry.id, index, id, !!image);
      }
      track('ask_friends');
      await send(`${API_URL}/s/${id}`);
    } catch (e) {
      const code = e instanceof ApiError ? e.code : 'server';
      const nameRefused = code === 'NAME_NOT_ALLOWED' || code === 'NAME_HIDDEN' || code === 'NAME_MISSING';
      setRefused(nameRefused);
      setMsg(nameRefused ? t.shareErr[code] : t.askFriendsFailed);
    } finally {
      setBusy(false);
    }
  };

  const total = votes ? votes.up + votes.down : 0;
  return (
    <View style={styles.wrap}>
      <View style={[styles.row, large && { flexDirection: 'column' }]}>
        {lead ? <View style={!large && { flex: 1 }}>{lead}</View> : null}
        <View style={!large && { flex: 1 }}>
          <Button kind="ghost" label={sid ? t.askFriendsAgain : t.askFriends} onPress={() => void ask()} loading={busy} style={{ paddingHorizontal: 12 }} />
        </View>
      </View>
      {msg ? (
        <View style={{ marginTop: S.sm, gap: S.sm }}>
          <Txt v="small" color={C.muted} accessibilityLiveRegion="polite">
            {msg}
          </Txt>
          {refused && <Button small kind="ghost" label={t.shareAnon} onPress={() => void ask(true)} loading={busy} style={{ alignSelf: 'flex-start' }} />}
        </View>
      ) : total > 0 && votes ? (
        <VoteBars up={votes.up} down={votes.down} />
      ) : (
        <Txt v="small" color={C.muted} style={{ marginTop: S.sm }}>
          {sid ? t.askFriendsWaiting : t.askFriendsHint}
        </Txt>
      )}
    </View>
  );
}

/** Friends' votes as two bars that fill to their share, like the vote page: "Giysin %75 · 9 oy". */
function VoteBars({ up, down }: { up: number; down: number }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const total = up + down;
  const pu = total ? Math.round((up * 100) / total) : 0;
  const rows = [
    { key: 'up', label: t.voteUp, n: up, p: pu, color: C.accent },
    { key: 'down', label: t.voteDown, n: down, p: total ? 100 - pu : 0, color: C.muted },
  ];
  const still = useReducedMotion();
  const [grow] = useState(() => new Animated.Value(0));
  useEffect(() => {
    if (still) return grow.setValue(1);
    grow.setValue(0);
    Animated.timing(grow, { toValue: 1, duration: 900, easing: Easing.out(Easing.cubic), useNativeDriver: false }).start();
  }, [grow, up, down, still]);
  const pct = (p: number) => (locale === 'tr' ? `%${p}` : `${p}%`);
  return (
    <View style={{ gap: 8, marginTop: S.md }} accessible accessibilityLabel={rows.map((r) => `${r.label} ${pct(r.p)}, ${fmt(t.votesN, { n: r.n })}`).join('. ')}>
      {rows.map((r) => (
        <View key={r.key}>
          <View style={styles.voteHead}>
            <Txt v="smallSemi" numberOfLines={1} style={{ flexShrink: 1 }}>
              {r.label}
            </Txt>
            <Txt v="tiny" color={C.textDim}>
              {pct(r.p)} · {fmt(t.votesN, { n: r.n })}
            </Txt>
          </View>
          <View style={styles.track}>
            <Animated.View
              style={[
                styles.fill,
                { backgroundColor: r.color, width: grow.interpolate({ inputRange: [0, 1], outputRange: ['0%', `${r.p}%`] }) },
              ]}
            />
          </View>
        </View>
      ))}
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    wrap: { marginTop: S.xl },
    row: { flexDirection: 'row', gap: S.sm },
    voteHead: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline', gap: 8 },
    track: { height: 6, borderRadius: R.pill, backgroundColor: C.paper3, overflow: 'hidden', marginTop: 4 },
    fill: { height: '100%', borderRadius: R.pill },
  }),
);
