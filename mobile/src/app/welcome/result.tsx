import { Redirect, router, useLocalSearchParams, type Href } from 'expo-router';
import { useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';

import { Garment } from '@/components/garments';
import { StylePicker } from '@/components/StylePicker';
import { Tray } from '@/components/Tray';
import { Button, Panel, Sheet, Txt } from '@/components/ui';
import { WelcomeFrame } from '@/components/WelcomeFrame';
import { STYLE_PREVIEW, STYLES } from '@/lib/catalog';
import { useLocale, useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { goBack } from '@/lib/openTab';
import { resetQuiz, useAnswers, useQuiz } from '@/lib/quizStore';
import { useStore } from '@/lib/store';
import { percentages, QUIZ_LENGTH, topStyles, toWeights, withStyles } from '@/lib/styleQuiz';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import type { Style } from '@/lib/types';

/** "Your style": the three strongest styles with their shares, open to correction before they are saved. */
export default function QuizResult() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const { from } = useLocalSearchParams<{ from?: string }>();
  const fit = useStore((s) => s.profile.fit);
  const setProfile = useStore((s) => s.setProfile);
  const answers = useAnswers(fit);
  const edited = useQuiz((s) => s.edited);
  const [picking, setPicking] = useState<Style[] | null>(null);
  const [saved, setSaved] = useState(false);

  // the answers are only in memory: a reloaded page starts the quiz again
  if (answers.length < QUIZ_LENGTH && !saved) return <Redirect href={{ pathname: '/welcome/quiz', params: from ? { from } : {} }} />;

  const weights = edited?.weights ?? toWeights(answers, STYLES);
  const top = edited?.styles ?? topStyles(weights, STYLES);
  const shares = percentages(weights, top);

  const share = (n: number) => (locale === 'tr' ? `%${n}` : `${n}%`);

  const save = () => {
    setProfile({ styleWeights: weights, styles: top });
    if (!from) return router.push('/welcome/cut');
    setSaved(true);
    resetQuiz();
    router.dismissTo(from as Href);
  };

  return (
    <WelcomeFrame
      step={from ? undefined : 2}
      onBack={() => goBack('/welcome/quiz')}
      title={t.quizResult}
      hint={t.quizResultHint}
      footer={
        <View style={{ gap: 10 }}>
          <Button label={from ? t.save : t.next} onPress={save} />
          <Button kind="ghost" label={t.quizEdit} onPress={() => setPicking(top)} />
        </View>
      }>
      <Panel style={{ gap: S.lg }}>
        {shares.map(({ style, percent }) => (
          <View key={style} style={styles.row} accessible accessibilityLabel={`${t.style[style]}, ${share(percent)}. ${t.styleDesc[style]}`}>
            <Tray style={styles.tray}>
              {STYLE_PREVIEW[style].garments.map((g, i) => (
                <View key={g} style={{ marginHorizontal: -7 }}>
                  <Garment type={g} color={STYLE_PREVIEW[style].colors[i]} size={i === 2 ? 40 : 50} />
                </View>
              ))}
            </Tray>
            <View style={{ flex: 1, minWidth: 0 }}>
              <View style={styles.name}>
                <Txt v="h3" style={{ flexShrink: 1 }}>
                  {t.style[style]}
                </Txt>
                <Txt v="h3">{share(percent)}</Txt>
              </View>
              <View style={styles.track}>
                <View style={[styles.fill, { width: `${percent}%` }]} />
              </View>
              <Txt v="tiny" color={C.muted}>
                {t.styleDesc[style]}
              </Txt>
            </View>
          </View>
        ))}
      </Panel>
      <Sheet visible={!!picking} onClose={() => setPicking(null)} title={t.quizEditTitle}>
        <ScrollView showsVerticalScrollIndicator={false}>
          {picking && <StylePicker value={picking} onChange={setPicking} />}
        </ScrollView>
        <Button
          label={t.done}
          style={{ marginTop: S.md }}
          onPress={() => {
            if (picking && picking.join() !== top.join()) {
              useQuiz.setState({ edited: { weights: withStyles(weights, picking, STYLES), styles: picking } });
              track('prefs_changed');
            }
            setPicking(null);
          }}
        />
      </Sheet>
    </WelcomeFrame>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    row: { flexDirection: 'row', alignItems: 'center', gap: S.md },
    tray: { width: 124, height: 84, borderRadius: R.card - 8, flexDirection: 'row', alignItems: 'center', justifyContent: 'center' },
    name: { flexDirection: 'row', justifyContent: 'space-between', gap: S.sm },
    track: { height: 6, borderRadius: 3, backgroundColor: C.rule, marginVertical: 8, overflow: 'hidden' },
    fill: { height: 6, borderRadius: 3, backgroundColor: C.ink },
  }),
);
