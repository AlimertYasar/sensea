import { StyleSheet, View } from 'react-native';

import { StylePicker } from '@/components/StylePicker';
import { Screen, Segmented, TopBar, Txt } from '@/components/ui';
import { FITS } from '@/lib/catalog';
import { useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { useStore } from '@/lib/store';
import { S, makeStyles, useColors } from '@/lib/theme';

export default function StyleSettings() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const profile = useStore((s) => s.profile);
  const setProfile = useStore((s) => s.setProfile);
  return (
    <Screen>
      <TopBar />
      <Txt v="h1" accessibilityRole="header">
        {t.styleAndFit}
      </Txt>

      <View style={styles.block}>
        <Txt v="h3">{t.yourStyle}</Txt>
        <Txt v="small" color={C.textDim} style={styles.hint}>
          {t.styleScreenHint}
        </Txt>
        <StylePicker
          value={profile.styles}
          onChange={(st) => {
            setProfile({ styles: st, style: st[0] });
            track('prefs_changed');
          }}
        />
      </View>

      <View style={styles.block}>
        <Txt v="h3">{t.yourFit}</Txt>
        <Txt v="small" color={C.textDim} style={styles.hint}>
          {t.fitHint}
        </Txt>
        <Segmented options={FITS.map((f) => ({ key: f, label: t.fit[f] }))} value={profile.fit} onChange={(fit) => setProfile({ fit })} />
      </View>

      <View style={styles.block}>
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
    hint: { marginTop: 4, marginBottom: S.lg },
  }),
);
