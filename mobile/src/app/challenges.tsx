import Feather from '@expo/vector-icons/Feather';
import { router } from 'expo-router';
import { Pressable, StyleSheet, View } from 'react-native';

import { Screen, TopBar, Txt } from '@/components/ui';
import { ChallengeCheer } from '@/components/ChallengeCheer';
import { placeOf, weekEnd } from '@/lib/challenges';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { openTab } from '@/lib/openTab';
import { R, S, makeStyles, useColors, T } from '@/lib/theme';
import { useStore } from '@/lib/store';
import { useChallenges, useKeepChallenges } from '@/lib/useChallenges';

export default function Challenges() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  useKeepChallenges(); // opened by a link, this page has no tabs under it
  const w = useChallenges();
  const end = (w.week ? weekEnd(w.week.week) : null)?.toLocaleDateString(locale === 'tr' ? 'tr-TR' : 'en-GB', { day: 'numeric', month: 'long' });

  return (
    <Screen>
      <TopBar title={t.challengesTitle} />
      <Txt v="h1" accessibilityRole="header" style={{ marginTop: S.md }}>
        {fmt(t.challengesHead, { n: w.done })}
      </Txt>
      {end && (
        <Txt v="small" color={C.textDim} style={{ marginTop: 4 }}>
          {fmt(t.challengesHint, { date: end })}
        </Txt>
      )}

      <View style={{ marginTop: S.xl, gap: S.md }}>
        {w.list.map((c, i) => (
          <Pressable
            key={c.key}
            accessibilityRole="button"
            accessibilityLabel={`${t.challenge[c.key]}. ${c.done ? t.challengeDone : fmt(t.challengeProgress, { n: c.n, goal: c.goal })}`}
            accessibilityHint={t.challengeHint[c.key]}
            onPress={() => {
              const to = placeOf(c.key, useStore.getState().entries, new Date());
              if (to.startsWith('/result')) router.push(to as never);
              else openTab(to);
            }}
            style={({ pressed }) => [styles.card, c.done && styles.cardDone, pressed && { opacity: 0.85 }]}>
            <View style={[styles.num, c.done && styles.numDone]}>
              {c.done ? <Feather name="check" size={16} color={C.onBrand} /> : <Txt v="smallSemi">{i + 1}</Txt>}
            </View>
            <View style={{ flex: 1, gap: 6 }}>
              <Txt v="bodySemi">{t.challenge[c.key]}</Txt>
              <Txt v="small" color={C.textDim}>
                {t.challengeHint[c.key]}
              </Txt>
              <View style={styles.track}>
                <View style={[styles.fill, { width: `${(c.n / c.goal) * 100}%` }]} />
              </View>
              <Txt v="tiny" color={C.textDim}>
                {c.done ? t.challengeDone : `${c.n} / ${c.goal}`}
              </Txt>
            </View>
          </Pressable>
        ))}
      </View>

      <View style={styles.badges}>
        <View style={{ flex: 1 }}>
          <Txt v="small" color={C.textDim}>
            {t.badgesTotal}
          </Txt>
          <Txt style={styles.big}>{w.total}</Txt>
        </View>
        <View style={{ flex: 1 }}>
          <Txt v="small" color={C.textDim}>
            {t.badgesWeeks}
          </Txt>
          <Txt style={styles.big}>{w.weeks}</Txt>
        </View>
      </View>
      <Txt v="small" color={C.textDim} style={{ marginTop: S.md }}>
        {t.badgesHint}
      </Txt>
      <ChallengeCheer />
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    card: { flexDirection: 'row', gap: S.md, padding: S.lg, borderRadius: R.card, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface },
    cardDone: { borderColor: C.brand },
    num: { width: 30, height: 30, borderRadius: 15, borderWidth: 1, borderColor: C.line, alignItems: 'center', justifyContent: 'center' },
    numDone: { backgroundColor: C.brand, borderColor: C.brand },
    track: { height: 6, borderRadius: 3, backgroundColor: C.line, overflow: 'hidden', marginTop: 4 },
    fill: { height: 6, borderRadius: 3, backgroundColor: C.brand },
    badges: { flexDirection: 'row', marginTop: S.xl, paddingTop: S.lg, borderTopWidth: 1, borderTopColor: C.line },
    big: { ...T.h1, color: C.text, marginTop: 2 },
  }),
);
