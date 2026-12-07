import Feather from '@expo/vector-icons/Feather';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Platform, Pressable, Share, StyleSheet, View } from 'react-native';

import { Txt } from '@/components/ui';
import { API_URL, createShare, shareVotes } from '@/lib/api';
import { EMOTION_COLOR } from '@/lib/catalog';
import { resizeToBase64 } from '@/lib/media';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { useStore } from '@/lib/store';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import type { Entry, Outfit } from '@/lib/types';

/** "Ask your friends": a link where friends vote 👍/👎 on this outfit without signing in. */
export function AskFriends({ entry, outfit, index, photo }: { entry: Entry; outfit: Outfit; index: number; photo?: string }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const name = useStore((s) => s.profile.name);
  const setShareId = useStore((s) => s.setShareId);
  const sid = entry.shares?.[index];
  const [busy, setBusy] = useState(false);
  const [votes, setVotes] = useState<{ up: number; down: number } | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    if (sid) shareVotes(sid).then((v) => live && setVotes(v)).catch(() => {});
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
          setMsg(t.inviteCopied);
        } catch {
          setMsg(url);
        }
      }
    } else await Share.share({ message }).catch(() => {});
  };

  const ask = async () => {
    if (busy) return;
    setBusy(true);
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
          emotion: t.emotion[entry.rec.dominant],
          color: EMOTION_COLOR[entry.rec.dominant],
          items: outfit.items.map((i) => ({ name: i.name.slice(0, 60), color_hex: i.color_hex })),
          name: name || '',
          locale,
        });
        id = r.id;
        setShareId(entry.id, index, id, !!image);
      }
      track('ask_friends');
      await send(`${API_URL}/s/${id}`);
    } catch {
      setMsg(t.askFriendsFailed);
    } finally {
      setBusy(false);
    }
  };

  const total = votes ? votes.up + votes.down : 0;
  return (
    <Pressable accessibilityRole="button" onPress={ask} style={({ pressed }) => [styles.box, pressed && { opacity: 0.85 }]}>
      <View style={styles.icon}>
        {busy ? <ActivityIndicator color={C.text} /> : <Feather name="users" size={18} color={C.text} />}
      </View>
      <View style={{ flex: 1, gap: 2 }}>
        <Txt v="bodySemi">{sid ? t.askFriendsAgain : t.askFriends}</Txt>
        {msg ? (
          <Txt v="tiny" color={C.textDim}>
            {msg}
          </Txt>
        ) : total > 0 && votes ? (
          <View style={{ gap: 6 }}>
            <View style={styles.bar}>
              <View style={{ flex: votes.up || 0.001, backgroundColor: C.brand }} />
              <View style={{ flex: votes.down || 0.001, backgroundColor: C.line }} />
            </View>
            <Txt v="tiny" color={C.textDim}>
              {fmt(t.askFriendsVotes, { up: votes.up, down: votes.down })}
            </Txt>
          </View>
        ) : (
          <Txt v="tiny" color={C.textDim}>
            {sid ? t.askFriendsWaiting : t.askFriendsHint}
          </Txt>
        )}
      </View>
      <Feather name="share" size={16} color={C.textDim} />
    </Pressable>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    box: { flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.md, padding: S.md, borderRadius: R.card, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface },
    icon: { width: 40, height: 40, borderRadius: 20, backgroundColor: C.bg, alignItems: 'center', justifyContent: 'center' },
    bar: { flexDirection: 'row', height: 6, borderRadius: 3, overflow: 'hidden', gap: 2, marginTop: 4 },
  }),
);
