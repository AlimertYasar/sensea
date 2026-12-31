import Feather from '@expo/vector-icons/Feather';
import { Redirect, router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Look, LOOK_RATIO } from '@/components/Look';
import { SwipeDeck, type DeckItem, type Way } from '@/components/SwipeDeck';
import { Button, tap, Txt, useLargeText } from '@/components/ui';
import { WelcomeFrame } from '@/components/WelcomeFrame';
import { FITS } from '@/lib/catalog';
import { fmt, useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { goBack } from '@/lib/openTab';
import { QUIZ_STEP, resetQuiz, saveAnswer, undoTo, upcomingCard, useAnswers, useQuiz } from '@/lib/quizStore';
import { useStore } from '@/lib/store';
import { photoKey, QUIZ_LENGTH, type Answer, type QuizCard } from '@/lib/styleQuiz';
import { lit, R, S, makeStyles, useColors } from '@/lib/theme';

const WAY: Record<Answer, Way> = { no: 'left', maybe: 'up', yes: 'right' };
const ANSWER: Record<Way, Answer> = { left: 'no', up: 'maybe', right: 'yes' };

/** The optional style quiz: twelve outfits on a model, one at a time. No style names: people should answer the look, not the label. */
export default function StyleQuiz() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const large = useLargeText();
  const { from = '/settings/style' } = useLocalSearchParams<{ from?: string }>();
  const { width, height } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const fit = useStore((s) => s.profile.fit);
  const given = useAnswers(fit);
  const turn = useQuiz((s) => s.turn);
  // back from the result: the last card is open again
  const before = given.length >= QUIZ_LENGTH ? given.slice(0, QUIZ_LENGTH - 1) : given;
  const card = upcomingCard(fit, before);
  const [leaving, setLeaving] = useState<{ key: string; way: Way; thrown: boolean } | null>(null);
  const key = `${card?.id}:${turn}`;
  const way = leaving?.key === key ? leaving.way : null;
  // goes up when the last card has been answered: coming back from the result, it lies there again
  const [round, setRound] = useState(0);

  // an older account without a section: that comes first
  if (!FITS.includes(fit)) return <Redirect href={{ pathname: '/welcome', params: { from } }} />;
  if (!card) return null;
  // the cards that can follow wait under this one, each with the answers that lead to it
  const coming = new Map<string, { card: QuizCard; after: Way[] }>();
  for (const answer of ['yes', 'maybe', 'no'] as Answer[]) {
    const c = upcomingCard(fit, [...before, { card, answer }]);
    if (c) coming.set(c.id, { card: c, after: [...(coming.get(c.id)?.after ?? []), WAY[answer]] });
  }

  const leave = (w: Way, thrown = false) => {
    if (way) return; // already on its way out
    tap();
    setLeaving({ key, way: w, thrown });
  };
  const gone = (w: Way) => {
    if (saveAnswer(fit, before, card, ANSWER[w])) return;
    track('taste_quiz_done');
    setTimeout(() => setRound((r) => r + 1), 500); // once the result covers this screen
    router.push({ pathname: '/welcome/result', params: { from } });
  };
  const later = () => {
    track('taste_quiz_skip');
    resetQuiz();
    if (from === QUIZ_STEP) return router.replace('/welcome/cut');
    goBack(from); // their styles stay as they are ("casual" unless they chose some before)
  };

  const n = before.length + 1;
  // the outfit gives way on short screens, so the answers are always in view
  const lookH = Math.max(260, Math.min((Math.min(width, 440) - 2 * S.gutter) / LOOK_RATIO, height - insets.top - insets.bottom - 312));
  const lookW = lookH * LOOK_RATIO;
  const item = (c: QuizCard, after: Way[] | null): DeckItem => ({
    key: `${c.id}:${round}`,
    after,
    node: (
      <View
        style={styles.look}
        {...(after
          ? {}
          : {
              accessible: true,
              accessibilityRole: 'image' as const,
              accessibilityLiveRegion: 'polite' as const,
              accessibilityLabel: fmt(t.quizCard, { n, total: QUIZ_LENGTH, pieces: c.pieces.map(([type]) => t.garment[type]).join(', ') }),
            })}>
        <Look photo={photoKey(c.id, fit)} pieces={c.pieces} size={lookW} style={styles.photo} />
      </View>
    ),
  });

  return (
    <WelcomeFrame
      compact
      stillLight
      part={before.length / QUIZ_LENGTH}
      onBack={() => goBack(from)}
      skip={{ label: t.quizLater, onPress: later }}
      title={t.quizTitle}
      hint={t.quizHint}
      footer={
        <View style={[styles.answers, large && { flexDirection: 'column-reverse' }]}>
          {(['no', 'maybe', 'yes'] as Answer[]).map((a) => (
            <Button
              key={a}
              kind="ghost"
              label={a === 'no' ? t.quizNo : a === 'maybe' ? t.quizMaybe : t.quizYes}
              onPress={() => leave(WAY[a])}
              style={large ? undefined : [styles.answer, { flexGrow: a === 'maybe' ? 1.3 : 1 }]}
              testID={`quiz-${a}`}
            />
          ))}
        </View>
      }>
      <SwipeDeck
        items={[item(card, null), ...[...coming.values()].map((c) => item(c.card, c.after))]}
        height={lookH}
        leaving={leaving?.thrown ? null : way}
        locked={!!way}
        onSwipe={(w) => leave(w, true)}
        onGone={gone}
        leftLabel={t.quizNo}
        rightLabel={t.quizYes}
      />
      <View style={styles.under}>
        <Txt v="small" color={C.muted}>
          {n} / {QUIZ_LENGTH}
        </Txt>
        {before.length > 0 && (
          <Pressable
            accessibilityRole="button"
            onPress={() => {
              if (way) return;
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
    answers: { flexDirection: 'row', gap: 8 },
    answer: { flexBasis: 0, paddingHorizontal: 6 },
    under: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', minHeight: 44, marginTop: S.sm },
    undo: { flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 44, paddingLeft: S.md },
  }),
);
