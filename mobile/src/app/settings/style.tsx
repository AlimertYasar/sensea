import { router } from 'expo-router';
import { StyleSheet, View } from 'react-native';

import { CoveragePicker } from '@/components/CoveragePicker';
import { CutPicker } from '@/components/CutPicker';
import { Row } from '@/components/settings';
import { StylePicker } from '@/components/StylePicker';
import { Button, Chip, Panel, Screen, Segmented, TopBar, Txt } from '@/components/ui';
import { AGE_RANGES, FITS, STYLES } from '@/lib/catalog';
import { fmt, useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { openQuiz } from '@/lib/quizStore';
import { useStore } from '@/lib/store';
import { withStyles } from '@/lib/styleQuiz';
import { S, makeStyles, useColors } from '@/lib/theme';

export default function StyleSettings() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const profile = useStore((s) => s.profile);
  const setProfile = useStore((s) => s.setProfile);
  const avoided = profile.avoidColors.length + profile.avoidTypes.length;
  return (
    <Screen>
      <TopBar />
      <Txt v="h1" accessibilityRole="header">
        {t.styleAndFit}
      </Txt>

      <Panel style={styles.quiz}>
        <Txt v="h3">{t.quizName}</Txt>
        <Txt v="small" color={C.textDim} style={{ marginTop: 4 }}>
          {t.quizPitch}
        </Txt>
        <Button label={profile.styleWeights ? t.quizAgain : t.quizStart} kind="ghost" onPress={() => openQuiz('/settings/style')} style={{ marginTop: S.md }} />
      </Panel>

      <View style={styles.block}>
        <Txt v="h3">{t.yourStyle}</Txt>
        <Txt v="small" color={C.textDim} style={styles.hint}>
          {t.styleScreenHint}
        </Txt>
        <StylePicker
          value={profile.styles}
          onChange={(st) => {
            // keep the quiz's shares in step with a change made by hand
            setProfile({ styles: st, ...(profile.styleWeights ? { styleWeights: withStyles(profile.styleWeights, st, STYLES) } : {}) });
            track('prefs_changed');
          }}
        />
      </View>

      <View style={styles.afterRow}>
        <Txt v="h3">{t.yourFit}</Txt>
        <Txt v="small" color={C.textDim} style={styles.hint}>
          {t.fitHint}
        </Txt>
        <Segmented options={FITS.map((f) => ({ key: f, label: t.fit[f] }))} value={profile.fit} onChange={(fit) => setProfile({ fit })} />
      </View>

      <View style={styles.block}>
        <Txt v="h3">{t.ageSettings}</Txt>
        <Txt v="small" color={C.textDim} style={styles.hint}>
          {t.ageSettingsHint}
        </Txt>
        <View style={styles.chips}>
          {AGE_RANGES.map((a) => (
            <Chip
              key={a}
              label={t.ageRange[a]}
              selected={profile.ageRange === a}
              onPress={() => {
                setProfile({ ageRange: profile.ageRange === a ? null : a });
                track('prefs_changed');
              }}
            />
          ))}
        </View>
      </View>

      <View style={styles.block}>
        <Txt v="h3">{t.cutSettings}</Txt>
        <Txt v="small" color={C.textDim} style={styles.cutHint}>
          {t.cutHint}
        </Txt>
        <CutPicker
          value={profile.fitPref}
          onChange={(fitPref) => {
            setProfile({ fitPref });
            track('prefs_changed');
          }}
        />
      </View>

      {profile.fit === 'womenswear' ? (
        <View style={styles.block}>
          <CoveragePicker
            young={profile.ageRange === '13-17'}
            value={profile.coverage}
            onChange={(coverage) => {
              setProfile({ coverage });
              track('prefs_changed');
            }}
          />
        </View>
      ) : null}

      <View style={styles.row}>
        <Row
          icon="slash"
          label={t.avoidRow}
          value={avoided ? fmt(t.avoidCount, { c: profile.avoidColors.length, p: profile.avoidTypes.length }) : t.avoidNone}
          onPress={() => router.push('/settings/avoid')}
        />
      </View>

      <View style={styles.afterRow}>
        <Txt v="h3">{t.outerwearTitle}</Txt>
        <Txt v="small" color={C.textDim} style={styles.hint}>
          {t.outerwearSettingsHint}
        </Txt>
        <Segmented
          options={[
            { key: 'yes', label: t.yes },
            { key: 'no', label: t.no },
          ]}
          value={profile.outerwear === false ? 'no' : 'yes'}
          onChange={(v) => {
            setProfile({ outerwear: v === 'yes' });
            track('prefs_changed');
          }}
        />
      </View>
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    block: { marginTop: S.xl, paddingTop: S.xl, borderTopWidth: 1, borderTopColor: C.line },
    chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
    row: { marginTop: S.xl, borderTopWidth: 1, borderTopColor: C.line },
    afterRow: { paddingTop: S.xl }, // the row above draws the line
    quiz: { marginTop: S.xl },
    cutHint: { marginTop: 4, marginBottom: S.sm },
    hint: { marginTop: 4, marginBottom: S.lg },
  }),
);
