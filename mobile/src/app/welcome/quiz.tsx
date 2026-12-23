import Feather from '@expo/vector-icons/Feather';
import { Redirect, router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Look, LOOK_RATIO } from '@/components/Look';
import { SwipeCard, type Way } from '@/components/SwipeCard';
import { Button, tap, Txt } from '@/components/ui';
import { WelcomeFrame } from '@/components/WelcomeFrame';
import { FITS } from '@/lib/catalog';
import { fmt, useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { goBack } from '@/lib/openTab';
import { resetQuiz, saveAnswer, undoTo, upcomingCard, useAnswers, useQuiz } from '@/lib/quizStore';
import { useStore } from '@/lib/store';
import { photoKey, QUIZ_LENGTH, type Answer } from '@/lib/styleQuiz';
import { lit, R, S, makeStyles, useColors } from '@/lib/theme';

const WAY: Record<Answer, Way> = { no: 'left', maybe: 'up', yes: 'right' };
const ANSWER: Record<Way, Answer> = { left: 'no', up: 'maybe', right: 'yes' };

/** Step 2: twelve outfits on a model, one at a time. No style names: people should answer the look, not the label. */
export default function StyleQuiz() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const { from } = useLocalSearchParams<{ from?: string }>();
  const { width, height } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const fit = useStore((s) => s.profile.fit);
  const given = useAnswers(fit);
  const turn = useQuiz((s) => s.turn);
  // back from the result: the last card is open again
  const before = given.length >= QUIZ_LENGTH ? given.slice(0, QUIZ_LENGTH - 1) : given;
  const card = upcomingCard(fit, before);
  const [leaving, setLeaving] = useState<{ key: string; way: Way } | null>(null);
  const key = `${card?.id}:${turn}`;
  const way = leaving?.key === key ? leaving.way : null;

  // an older account without a section: that comes first
  if (!FITS.includes(fit)) return <Redirect href={{ pathname: '/welcome', params: from ? { from } : {} }} />;
  if (!card) return null;
  // the photos that can follow are loaded behind this one, so the next card does not flash
  const coming = new Set((['yes', 'maybe', 'no'] as Answer[]).map((answer) => upcomingCard(fit, [...before, { card, answer }])));

  const leave = (w: Way) => {
    if (way) return; // already on its way out
    tap();
    setLeaving({ key, way: w });
  };
  const gone = (w: Way) => {
    if (saveAnswer(fit, before, card, ANSWER[w])) return;
    track('taste_quiz_done');
    router.push({ pathname: '/welcome/result', params: from ? { from } : {} });
  };
  const later = () => {
    track('taste_quiz_skip');
    resetQuiz();
    if (from) goBack(from);
    else router.push('/welcome/cut'); // their styles stay as they are ("casual" unless they chose some before)
  };

  const n = before.length + 1;
  // the outfit gives way on short screens, so the answers are always in view
  const lookH = Math.max(260, Math.min((Math.min(width, 440) - 2 * S.gutter) / LOOK_RATIO, height - insets.top - insets.bottom - 312));
  const lookW = lookH * LOOK_RATIO;
  const pieces = card.pieces.map(([type]) => t.garment[type]).join(', ');

  return (
    <WelcomeFrame
      compact
      step={from ? undefined : 2}
      part={before.length / QUIZ_LENGTH}
      onBack={() => goBack(from ?? '/welcome')}
      skip={{ label: t.quizLater, onPress: later }}
      title={t.quizTitle}
      hint={t.quizHint}
      footer={
        <View style={styles.answers}>
          {(['no', 'maybe', 'yes'] as Answer[]).map((a) => (
            <Button
              key={a}
              kind="ghost"
              label={a === 'no' ? t.quizNo : a === 'maybe' ? t.quizMaybe : t.quizYes}
              onPress={() => leave(WAY[a])}
              style={[styles.answer, { flexGrow: a === 'maybe' ? 1.3 : 1 }]}
              testID={`quiz-${a}`}
            />
          ))}
        </View>
      }>
      <SwipeCard key={key} leaving={way} onSwipe={leave} onGone={gone} leftLabel={t.quizNo} rightLabel={t.quizYes}>
        <View
          style={styles.look}
          accessible
          accessibilityRole="image"
          accessibilityLiveRegion="polite"
          accessibilityLabel={fmt(t.quizCard, { n, total: QUIZ_LENGTH, pieces })}>
          <Look photo={photoKey(card.id, fit)} pieces={card.pieces} size={lookW} style={styles.photo} />
        </View>
      </SwipeCard>
      <View style={styles.coming} aria-hidden pointerEvents="none">
        {[...coming].map((c) => c && <Look key={c.id} photo={photoKey(c.id, fit)} pieces={[]} size={2} />)}
      </View>
      <View style={styles.under}>
        <Txt v="small" color={C.muted}>
          {n} / {QUIZ_LENGTH}
        </Txt>
        {before.length > 0 && (
          <Pressable
            accessibilityRole="button"
            onPress={() => {
              tap();
              undoTo(fit, before.slice(0, -1));
            }}
            style={({ pressed }) => [styles.undo, pressed && { opacity: 0.6 }]}>
            <Feather name="corner-up-left" size={16} color={C.ink} />
            <Txt v="smallSemi">{t.quizUndo}</Txt>
          </Pressable>
        )}
      </View>
    </WelcomeFrame>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    look: { alignSelf: 'center', borderRadius: R.panel, ...lit(C) },
    photo: { borderRadius: R.panel },
    coming: { position: 'absolute', opacity: 0 },
    answers: { flexDirection: 'row', gap: 8 },
    answer: { flexBasis: 0, paddingHorizontal: 6 },
    under: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', minHeight: 44, marginTop: S.sm },
    undo: { flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 44, paddingLeft: S.md },
  }),
);
