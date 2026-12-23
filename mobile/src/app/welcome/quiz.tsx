import Feather from '@expo/vector-icons/Feather';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Garment } from '@/components/garments';
import { SwipeCard, type Way } from '@/components/SwipeCard';
import { Tray } from '@/components/Tray';
import { TraySeats } from '@/components/TraySeats';
import { Button, Panel, tap, Txt } from '@/components/ui';
import { WelcomeFrame } from '@/components/WelcomeFrame';
import { GARMENT_SLOTS } from '@/lib/catalog';
import { fmt, useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { goBack } from '@/lib/openTab';
import { resetQuiz, saveAnswer, undoTo, upcomingCard, useAnswers, useQuiz } from '@/lib/quizStore';
import { useStore } from '@/lib/store';
import { QUIZ_LENGTH, type Answer, type QuizCard } from '@/lib/styleQuiz';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import type { OutfitItem } from '@/lib/types';

const WAY: Record<Answer, Way> = { no: 'left', maybe: 'up', yes: 'right' };
const ANSWER: Record<Way, Answer> = { left: 'no', up: 'maybe', right: 'yes' };

const itemsOf = (card: QuizCard): OutfitItem[] =>
  card.pieces.map(([type, color_hex]) => ({ slot: GARMENT_SLOTS[type], type, name: '', color_hex, color_name: '' }));

/** Step 2: twelve outfits, one at a time. No style names: people should answer the look, not the label. */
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

  if (!card) return null;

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
  const trayW = Math.min(width, 640) - 2 * S.gutter;
  // the outfit gives way on short screens, so the answers are always in view
  const trayH = Math.max(240, Math.min(trayW * 1.15, height - insets.top - insets.bottom - 330));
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
        <Panel padded={false}>
          <View accessible accessibilityRole="image" accessibilityLiveRegion="polite" accessibilityLabel={fmt(t.quizCard, { n, total: QUIZ_LENGTH, pieces })}>
            <Tray style={{ height: trayH, borderRadius: R.panel }}>
              <View style={{ paddingVertical: S.md }}>
                <TraySeats
                  items={itemsOf(card)}
                  width={trayW}
                  height={trayH - 2 * S.md}
                  piece={(it, size) => <Garment type={it.type} color={it.color_hex} size={size} tight />}
                />
              </View>
            </Tray>
          </View>
        </Panel>
      </SwipeCard>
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

const useStyles = makeStyles(() =>
  StyleSheet.create({
    answers: { flexDirection: 'row', gap: 8 },
    answer: { flexBasis: 0, paddingHorizontal: 6 },
    under: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', minHeight: 44, marginTop: S.sm },
    undo: { flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 44, paddingLeft: S.md },
  }),
);
