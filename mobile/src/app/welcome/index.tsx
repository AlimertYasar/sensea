import Feather from '@expo/vector-icons/Feather';
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { Garment } from '@/components/garments';
import { Tray } from '@/components/Tray';
import { Button, Panel, tap, Txt } from '@/components/ui';
import { WelcomeFrame } from '@/components/WelcomeFrame';
import { FITS } from '@/lib/catalog';
import { useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { useStore } from '@/lib/store';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import type { Fit } from '@/lib/types';

const EXAMPLE: Record<Fit, [string, string][]> = {
  womenswear: [['blouse', '#E9DFCB'], ['skirt', '#8A5A36'], ['heels', '#1B1B1E']],
  menswear: [['shirt', '#C9D3DE'], ['trousers', '#3A3D42'], ['loafers', '#4A3224']],
  unisex: [['hoodie', '#B9B2A5'], ['jeans', '#5E7C9F'], ['sneakers', '#F3F1EC']],
};

/** Step 1: the clothing section outfits are built from. */
export default function WelcomeFit() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const setProfile = useStore((s) => s.setProfile);
  const [fit, setFit] = useState<Fit>(() => useStore.getState().profile.fit);
  useEffect(() => track('taste_start'), []);

  const next = () => {
    setProfile({ fit });
    track('taste_fit_done');
    router.push('/welcome/quiz');
  };

  return (
    <WelcomeFrame step={1} title={t.tasteFitTitle} hint={t.tasteFitHint} footer={<Button label={t.next} onPress={next} />}>
      <Panel style={{ gap: 10, padding: 10 }}>
        <View accessibilityRole="radiogroup" accessibilityLabel={t.tasteFitTitle} style={{ gap: 10 }}>
          {FITS.map((f) => {
            const on = f === fit;
            return (
              <Pressable
                key={f}
                accessibilityRole="radio"
                accessibilityState={{ checked: on }}
                aria-checked={on}
                accessibilityLabel={`${t.fit[f]}. ${t.tasteFitDesc[f]}`}
                onPress={() => {
                  tap();
                  setFit(f);
                }}
                style={({ pressed }) => [styles.option, on && styles.optionOn, pressed && !on && { opacity: 0.8 }]}>
                <Tray style={styles.tray}>
                  {EXAMPLE[f].map(([type, color]) => (
                    <View key={type} style={{ marginHorizontal: -6 }}>
                      <Garment type={type} color={color} size={54} />
                    </View>
                  ))}
                </Tray>
                <View style={{ flex: 1 }}>
                  <Txt v="h3">{t.fit[f]}</Txt>
                  <Txt v="tiny" color={C.muted}>
                    {t.tasteFitDesc[f]}
                  </Txt>
                </View>
                <View style={[styles.check, on && styles.checkOn]}>{on && <Feather name="check" size={14} color={C.accentInk} />}</View>
              </Pressable>
            );
          })}
        </View>
      </Panel>
    </WelcomeFrame>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    option: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: S.md,
      padding: 8,
      paddingRight: S.md,
      borderRadius: R.card - 6,
      borderWidth: 2,
      borderColor: C.rule,
      backgroundColor: C.paper2,
    },
    optionOn: { borderColor: C.accent, backgroundColor: C.accentSoft },
    tray: { width: 156, height: 92, borderRadius: R.card - 10, flexDirection: 'row', alignItems: 'center', justifyContent: 'center' },
    check: { width: 24, height: 24, borderRadius: 12, borderWidth: 1, borderColor: C.muted, alignItems: 'center', justifyContent: 'center' },
    checkOn: { backgroundColor: C.accent, borderColor: C.accent },
  }),
);
