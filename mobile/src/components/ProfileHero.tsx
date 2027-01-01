import Feather from '@expo/vector-icons/Feather';
import { LinearGradient } from 'expo-linear-gradient';
import { useEffect, useMemo, useState } from 'react';
import { AccessibilityInfo, Platform, Pressable, StyleSheet, View } from 'react-native';
import Animated, { useReducedMotion } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { EMOTION_COLOR } from '@/lib/catalog';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { glowColor } from '@/lib/moodLight';
import { openTab } from '@/lib/openTab';
import { buildThreads, lightLine, MAX_NAMED, shareThreads, type LightState } from '@/lib/profileLight';
import { S, makeStyles, mix, useColors, withAlpha } from '@/lib/theme';
import type { EmotionKey } from '@/lib/types';
import { BrandBar } from './BrandBar';
import { MoodLight } from './MoodLight';
import { Screen, tap, Txt, useLargeText } from './ui';

// px under the sentence: the middle of the light, and where the feelings (or the line that leads to Bugün) begin
const LIGHT_AT = 52;
const NAMES_AT = 117;
const ACTION_AT = 103;
const BAR_H = 60;
const TEXT_GAP = 11;

/**
 * Profile's page with its top: the name on the night and the last 30 days as threads of light, one for each record.
 * The feelings under it can be picked out of the light.
 */
export function ProfileScreen({ name, light, children }: { name: string; light: LightState; children: React.ReactNode }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const insets = useSafeAreaInsets();
  const large = useLargeText();
  const reduced = useReducedMotion();
  const [picked, setPicked] = useState<EmotionKey | null>(null);
  // measured, and only ever taller: a longer sentence must not push the page down and back again
  const textOf = `${locale}:${name}:${light.state}`;
  const [text, setText] = useState({ of: textOf, h: 63 });
  const textH = text.of === textOf ? text.h : 63;
  const [rowH, setRowH] = useState(44);

  const full = light.state === 'full';
  const named = light.felt.slice(0, MAX_NAMED);
  const pick = named.some((f) => f.key === picked) ? picked : null;
  const [words, vars] = lightLine(t, light, pick);
  const line = fmt(words, vars);
  // iOS has no live regions
  useEffect(() => {
    if (Platform.OS === 'ios' && picked) AccessibilityInfo.announceForAccessibility(line);
  }, [picked, line]);

  const textEnd = insets.top + BAR_H + TEXT_GAP + textH;
  const rowAt = full ? NAMES_AT : ACTION_AT;
  const solid = textEnd + rowAt + rowH - 4;
  const height = solid + (full ? 26 : 32);
  const centre = textEnd + LIGHT_AT;

  const felt = light.felt.map((f) => `${f.key}:${f.n}`).join();
  const ribbons = useMemo(() => {
    if (!felt) return buildThreads([{ group: '', color: EMOTION_COLOR.calm, n: 3 }], centre, height, 0.24);
    const sets = felt.split(',').map((f) => f.split(':'));
    const threads = shareThreads(sets.map(([, n]) => Number(n)));
    return buildThreads(
      sets.map(([key], i) => ({ group: key, color: glowColor(EMOTION_COLOR[key as EmotionKey]), n: threads[i] })),
      centre,
      height,
    );
  }, [felt, centre, height]);

  const sky = (y: number) => mix(C.nightTop, C.nightLow, Math.min(1, y / solid));
  const behindText = sky(textEnd);
  const veilTop = textEnd - textH + 8;
  const underLight = sky(centre + 72);

  return (
    <Screen edges={[]} nightHeight={height}>
      <View style={[styles.hero, { height }]}>
        <MoodLight ribbons={ribbons} pick={pick} fourLayer noGrain height={height} fadeTo={C.paper} solid={solid / height} style={StyleSheet.absoluteFill} />
        {/* threads that wander behind the words fade out there */}
        <LinearGradient
          pointerEvents="none"
          colors={[withAlpha(behindText, 1), withAlpha(behindText, 0.92), withAlpha(behindText, 0)]}
          locations={[0, 0.8, 1]}
          style={[styles.veil, { top: veilTop, height: textEnd + 25 - veilTop }]}
        />
        <LinearGradient
          pointerEvents="none"
          colors={[withAlpha(underLight, 0), withAlpha(underLight, 1), withAlpha(underLight, 1), withAlpha(C.nightLow, 0)]}
          locations={[0, 28 / (solid - centre - 39), 0.85, 1]}
          style={[styles.veil, { top: centre + 39, height: solid - centre - 39 }]}
        />

        <View style={{ marginTop: insets.top }}>
          <BrandBar tint={C.nightInk} />
        </View>
        <View style={{ marginTop: TEXT_GAP, minHeight: textH }}>
          <View key={textOf} onLayout={(e) => setText({ of: textOf, h: Math.max(textH, Math.round(e.nativeEvent.layout.height)) })}>
            <Txt v="h1" color={C.nightInk} numberOfLines={2} accessibilityRole="header">
              {name}
            </Txt>
            <Txt v="body" color={C.nightMuted} style={styles.line} accessibilityLiveRegion="polite">
              {line}
            </Txt>
          </View>
        </View>

        <View style={{ marginTop: rowAt }}>
          <View onLayout={(e) => setRowH(Math.max(44, Math.round(e.nativeEvent.layout.height)))}>
            {full ? (
              <View style={[styles.names, large && styles.namesLarge]}>
                {named.map(({ key }) => {
                  const off = pick !== null && pick !== key;
                  return (
                    <Pressable
                      key={key}
                      testID={`felt-${key}`}
                      accessibilityRole="button"
                      accessibilityState={{ selected: pick === key }}
                      aria-pressed={pick === key}
                      accessibilityLabel={t.emotion[key]}
                      onPress={() => {
                        tap();
                        setPicked(pick === key ? null : key);
                      }}
                      style={({ pressed }) => [styles.name, large && named.length > 1 && styles.nameLarge, pressed && { opacity: 0.7 }]}>
                      <Animated.View style={{ opacity: off ? 0.62 : 1, transitionProperty: 'opacity', transitionDuration: reduced ? 0 : 220 }}>
                        <View style={[styles.thread, { backgroundColor: glowColor(EMOTION_COLOR[key]) }]} />
                        <Txt v="smallSemi" color={C.nightInk}>
                          {t.emotion[key]}
                        </Txt>
                      </Animated.View>
                    </Pressable>
                  );
                })}
              </View>
            ) : (
              // not a button's box: one more line of light, waiting to be lit
              <Pressable
                accessibilityRole="button"
                onPress={() => {
                  tap();
                  openTab('/?focus=1');
                }}
                style={({ pressed }) => [styles.action, pressed && { opacity: 0.7 }]}>
                <LinearGradient
                  colors={[EMOTION_COLOR.happy, withAlpha(EMOTION_COLOR.happy, 0.12)]}
                  start={{ x: 0, y: 0 }}
                  end={{ x: 1, y: 0 }}
                  style={styles.actionLine}
                />
                <View style={styles.actionText}>
                  <Txt v="bodySemi" color={C.nightInk} style={{ flex: 1 }}>
                    {light.state === 'never' ? t.lightFirst : t.lightNext}
                  </Txt>
                  <Feather name="arrow-right" size={20} color={C.nightInk} />
                </View>
              </Pressable>
            )}
          </View>
        </View>
      </View>
      {children}
    </Screen>
  );
}

const useStyles = makeStyles(() =>
  StyleSheet.create({
    hero: { marginHorizontal: -S.gutter, paddingHorizontal: S.gutter, overflow: 'hidden' },
    veil: { position: 'absolute', left: 0, right: 0 },
    line: { marginTop: 2 },
    names: { flexDirection: 'row', gap: 8 },
    namesLarge: { flexWrap: 'wrap' },
    name: { flex: 1, minHeight: 44, minWidth: 0 },
    nameLarge: { flexGrow: 1, flexShrink: 0, flexBasis: '45%' },
    thread: { height: 2, borderRadius: 1, marginBottom: 7 },
    action: { minHeight: 52 },
    actionLine: { height: 2, borderRadius: 1, marginBottom: 10 },
    actionText: { flexDirection: 'row', alignItems: 'center', gap: S.md },
  }),
);
