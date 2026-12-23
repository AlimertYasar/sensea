import Feather from '@expo/vector-icons/Feather';
import { Image } from 'expo-image';
import { memo } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { EMOTION_COLOR } from '@/lib/catalog';
import type { Share, SharedItem } from '@/lib/discover';
import { fmt, useT } from '@/lib/i18n';
import { moodsOf, seedOf } from '@/lib/moodLight';
import { HEART, R, lit, makeStyles, useColors } from '@/lib/theme';
import { Garment } from './garments';
import { MoodLight } from './MoodLight';
import { Tray } from './Tray';
import { TraySeats } from './TraySeats';
import { GlowDot, Panel, tap, Txt } from './ui';

/** The shared pieces on the tray: a wardrobe piece as its cleaned picture, everything else in dyed fabric. */
export function SharedBoard({ items, width, height, max }: { items: SharedItem[]; width: number; height: number; max?: number }) {
  return (
    <Tray style={{ width, height }}>
      <View style={{ paddingHorizontal: width * 0.03, paddingVertical: height * 0.02 }}>
        <TraySeats<SharedItem>
          items={items}
          max={max}
          width={width * 0.94}
          height={height * 0.96}
          piece={(it, s) =>
            it.own && it.image ? (
              <Image source={{ uri: it.image }} style={{ width: s * 0.92, height: s * 0.92, borderRadius: R.board }} contentFit="contain" />
            ) : (
              <Garment type={it.type} color={it.color_hex} size={s} tight />
            )
          }
        />
      </View>
    </Tray>
  );
}

/** "Made with AI", on every picture the app drew. */
export function AiTag({ style }: { style?: object }) {
  const styles = useStyles();
  const t = useT();
  const C = useColors();
  return (
    <View style={[styles.ai, style]} pointerEvents="none">
      <Txt v="tiny" color={C.boardInk} numberOfLines={2} maxFontSizeMultiplier={1.2}>
        {t.discoverAi}
      </Txt>
    </View>
  );
}

/** One shared outfit in the feed: the model photo, or its pieces under the feeling's light. */
export const DiscoverCard = memo(function DiscoverCard({
  share: s,
  width,
  onOpen,
  onLike,
  onSave,
}: {
  share: Share;
  width: number;
  /** none of these on the preview */
  onOpen?: (s: Share) => void;
  onLike?: (s: Share) => void;
  onSave?: (s: Share) => void;
}) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const lead = s.emotions[0]?.key ?? 'calm';
  const h = Math.round(width * 1.34);
  const light = Math.round(h * 0.26);
  const style = s.styles[0] ? t.style[s.styles[0]] : '';
  return (
    <Panel padded={false} style={[styles.card, { width }]}>
      <Pressable
        disabled={!onOpen}
        onPress={() => onOpen?.(s)}
        accessibilityRole="button"
        accessibilityLabel={[s.title, t.emotion[lead], style, fmt(t.discoverLikes, { n: s.likes })].filter(Boolean).join(', ')}
        style={({ pressed }) => pressed && { opacity: 0.85 }}>
        <View style={{ width, height: h, backgroundColor: C.board }}>
          {s.image ? (
            <>
              <Image
                source={{ uri: s.thumb ?? s.image }}
                style={StyleSheet.absoluteFill}
                contentFit="cover"
                contentPosition="top"
                transition={150}
                recyclingKey={s.id}
              />
              <AiTag style={styles.aiCard} />
            </>
          ) : (
            <>
              <MoodLight moods={moodsOf(s.emotions)} seed={seedOf(s.id)} horizon={0.6} height={light} animate={false} />
              <SharedBoard items={s.items} max={4} width={width} height={h - light} />
            </>
          )}
        </View>
        <View style={styles.meta}>
          <View style={styles.feeling}>
            <GlowDot color={EMOTION_COLOR[lead]} size={10} />
            <Txt v="title" numberOfLines={1} style={{ flexShrink: 1 }}>
              {t.emotion[lead]}
            </Txt>
          </View>
          <Txt v="tiny" color={C.muted} numberOfLines={1}>
            {style}
          </Txt>
        </View>
      </Pressable>
      <View style={styles.actions}>
        <Pressable
          disabled={!onLike || s.mine}
          onPress={() => {
            tap();
            onLike?.(s);
          }}
          accessibilityRole="button"
          accessibilityLabel={`${t.discoverLike}, ${fmt(t.discoverLikes, { n: s.likes })}`}
          aria-pressed={s.liked}
          accessibilityState={{ selected: s.liked }}
          style={({ pressed }) => [styles.action, pressed && { opacity: 0.6 }]}>
          <Feather name="heart" size={17} color={s.liked ? HEART : C.muted} />
          <Txt v="smallSemi" color={C.muted}>
            {s.likes}
          </Txt>
        </Pressable>
        {!s.mine || !onOpen ? (
          <Pressable
            disabled={!onSave}
            onPress={() => {
              tap();
              onSave?.(s);
            }}
            accessibilityRole="button"
            accessibilityLabel={s.saved ? t.discoverSaved : t.discoverSave}
            aria-pressed={s.saved}
            accessibilityState={{ selected: s.saved }}
            style={({ pressed }) => [styles.action, styles.save, pressed && { opacity: 0.6 }]}>
            <Feather name="bookmark" size={18} color={s.saved ? C.accent : C.muted} />
          </Pressable>
        ) : null}
      </View>
    </Panel>
  );
});

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    card: { overflow: 'hidden', borderRadius: R.card, ...lit(C) },
    ai: { paddingHorizontal: 8, paddingVertical: 3, borderRadius: R.pill, backgroundColor: C.photoFrame, opacity: 0.92 },
    // sits in the corner, so the whole sentence fits on a narrow phone
    aiCard: { position: 'absolute', left: 0, bottom: 0, maxWidth: '100%', borderRadius: 0, borderTopRightRadius: 12 },
    meta: { paddingHorizontal: 12, paddingTop: 10, gap: 2 },
    feeling: { flexDirection: 'row', alignItems: 'center', gap: 8 },
    actions: { flexDirection: 'row', justifyContent: 'space-between', paddingBottom: 2 },
    action: { flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 44, minWidth: 44, paddingHorizontal: 12 },
    save: { justifyContent: 'flex-end' },
  }),
);
