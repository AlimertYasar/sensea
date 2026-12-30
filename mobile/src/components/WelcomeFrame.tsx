import Feather from '@expo/vector-icons/Feather';
import { LinearGradient } from 'expo-linear-gradient';
import { StatusBar } from 'expo-status-bar';
import type React from 'react';
import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { LanguageSwitch } from '@/components/Intro';
import { MoodLight } from '@/components/MoodLight';
import { ThemeSwitch } from '@/components/ThemeSwitch';
import { Screen, tap, Txt } from '@/components/ui';
import { fmt, useT } from '@/lib/i18n';
import { CALM_MOODS } from '@/lib/moodLight';
import { S, makeStyles, useColors, withAlpha } from '@/lib/theme';

/** One step of the welcome flow: the night with calm light, progress, back and skip; the content rides on a panel. */
export function WelcomeFrame({
  step,
  of = 5,
  part = 1,
  onBack,
  skip,
  switches,
  title,
  hint,
  footer,
  compact,
  stillLight,
  children,
}: {
  /** which step this is, `of` how many; without it (the quiz) one bar shows `part` */
  step?: number;
  of?: number;
  /** how much of this step is done, 0–1 (the quiz moves card by card) */
  part?: number;
  onBack?: () => void;
  skip?: { label: string; onPress: () => void };
  /** language and theme, on the steps without a skip */
  switches?: boolean;
  title: string;
  hint: string;
  footer?: React.ReactNode;
  /** a smaller title, for the quiz: the outfit is what matters */
  compact?: boolean;
  /** the light holds still: the cards of the quiz have the phone to themselves */
  stillLight?: boolean;
  children: React.ReactNode;
}) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const insets = useSafeAreaInsets();
  // the light sits just under the words, however many lines they take
  const [wordsEnd, setWordsEnd] = useState(insets.top + (compact ? 124 : 200));
  const heroH = wordsEnd + 120;
  const bars = step ? Array.from({ length: of }, (_, i) => (i + 1 < step ? 1 : i + 1 === step ? part : 0)) : [part];
  return (
    <Screen edges={['bottom']} footer={footer}>
      <StatusBar style="light" />
      <View style={[styles.night, { height: heroH }]}>
        <MoodLight moods={CALM_MOODS} seed={11} horizon={1} height={heroH} fadeTo={C.paper} animate={!stillLight} style={StyleSheet.absoluteFill} />
        {/* keeps the ribbons from running through the words */}
        <LinearGradient
          colors={[C.nightTop, withAlpha(C.nightTop, 0.88), withAlpha(C.nightTop, 0)]}
          locations={[0, 0.8, 1]}
          style={[styles.shade, { height: wordsEnd + 28 }]}
        />
      </View>
      <View style={[styles.top, { marginTop: insets.top }]}>
        {onBack ? (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t.back}
            onPress={() => {
              tap();
              onBack();
            }}
            style={({ pressed }) => [styles.back, pressed && { opacity: 0.6 }]}>
            <Feather name="chevron-left" size={24} color={C.nightInk} />
          </Pressable>
        ) : null}
        <View
          style={styles.bars}
          accessible
          accessibilityRole="progressbar"
          accessibilityLabel={step ? fmt(t.tasteStep, { n: step, total: of }) : t.quizTitle}
          accessibilityValue={{ min: 0, max: 100, now: Math.round((bars.reduce((a, b) => a + b, 0) / bars.length) * 100) }}>
          {bars.map((v, i) => (
            <View key={i} style={styles.bar}>
              <View style={[styles.fill, { width: `${v * 100}%` }]} />
            </View>
          ))}
        </View>
        {skip ? (
          <Pressable
            accessibilityRole="button"
            onPress={() => {
              tap();
              skip.onPress();
            }}
            style={({ pressed }) => [styles.skip, pressed && { opacity: 0.6 }]}>
            <Txt v="smallSemi" color={C.nightInk} maxFontSizeMultiplier={1.3}>
              {skip.label}
            </Txt>
          </Pressable>
        ) : null}
        {switches ? (
          <>
            <LanguageSwitch night />
            <ThemeSwitch night />
          </>
        ) : null}
      </View>
      <Txt v="h1" color={C.nightInk} accessibilityRole="header" style={{ marginTop: compact ? S.md : S.xl }}>
        {title}
      </Txt>
      <View onLayout={(e) => setWordsEnd(Math.round(e.nativeEvent.layout.y + e.nativeEvent.layout.height))} style={{ marginTop: S.sm }}>
        <Txt v="body" color={C.nightMuted}>
          {hint}
        </Txt>
      </View>
      <View style={{ marginTop: compact ? S.lg : S.xl + S.sm }}>{children}</View>
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    shade: { position: 'absolute', top: 0, left: 0, right: 0 },
    night: { position: 'absolute', top: 0, left: 0, right: 0, overflow: 'hidden' },
    top: { flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 56 },
    back: { width: 44, height: 44, marginLeft: -10, alignItems: 'center', justifyContent: 'center' },
    bars: { flex: 1, flexDirection: 'row', gap: 6 },
    bar: { flex: 1, height: 4, borderRadius: 2, backgroundColor: withAlpha(C.nightInk, 0.22), overflow: 'hidden' },
    fill: { height: 4, borderRadius: 2, backgroundColor: C.nightInk },
    skip: { minWidth: 44, minHeight: 44, alignItems: 'flex-end', justifyContent: 'center' },
  }),
);
