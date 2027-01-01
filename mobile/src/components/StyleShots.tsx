import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { fmt, useT } from '@/lib/i18n';
import { openQuiz } from '@/lib/quizStore';
import { useStore } from '@/lib/store';
import { QUIZ_LENGTH } from '@/lib/styleQuiz';
import { S, makeStyles, useColors } from '@/lib/theme';
import { LOOK_RATIO, StyleLook } from './Look';
import { tap, Txt, TILE_SCALE, useLargeText } from './ui';

const SHOWN = 3;
const GAP = 10;

/** The chosen styles on a model, and the way to the style quiz for whoever hasn't taken it. */
export function StyleShots() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const large = useLargeText();
  const { styles: mine, fit, styleWeights } = useStore((s) => s.profile);
  const [width, setWidth] = useState(0);
  const shown = mine.slice(0, SHOWN);
  const size = (width - GAP * (SHOWN - 1)) / SHOWN; // always a third, however few there are
  const offer = !styleWeights && shown.length < SHOWN;
  const quiz = offer && (
    <Pressable
      accessibilityRole="button"
      onPress={() => {
        tap();
        openQuiz('/profile');
      }}
      style={({ pressed }) => [styles.quiz, large ? styles.quizLarge : { flex: 1, height: size / LOOK_RATIO }, pressed && { opacity: 0.7 }]}>
      <Txt v="bodySemi">{t.quizFind}</Txt>
      {(shown.length === 1 || large) && (
        <Txt v="small" color={C.muted}>
          {fmt(t.quizFindHint, { n: QUIZ_LENGTH })}
        </Txt>
      )}
    </Pressable>
  );
  return (
    <View onLayout={(e) => setWidth(e.nativeEvent.layout.width)} style={styles.box}>
      {width > 0 && (
        <View style={styles.row}>
          {shown.map((s) => (
            <Pressable
              key={s}
              testID={`style-${s}`}
              accessibilityRole="button"
              accessibilityLabel={t.style[s]}
              onPress={() => {
                tap();
                router.push('/settings/style');
              }}
              style={({ pressed }) => [{ width: size }, pressed && { opacity: 0.7 }]}>
              <StyleLook value={s} fit={fit} size={size} style={styles.photo} />
              <Txt v="smallSemi" maxFontSizeMultiplier={TILE_SCALE} style={styles.name}>
                {t.style[s]}
              </Txt>
            </Pressable>
          ))}
          {!large && quiz}
        </View>
      )}
      {large && quiz}
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    box: { marginBottom: 14, gap: S.md },
    row: { flexDirection: 'row', gap: GAP },
    photo: { borderRadius: 14 },
    name: { marginTop: S.sm },
    quiz: { borderWidth: 1, borderColor: C.outline, borderRadius: 16, padding: S.lg, justifyContent: 'flex-end', gap: S.xs },
    quizLarge: { minHeight: 44 },
  }),
);
