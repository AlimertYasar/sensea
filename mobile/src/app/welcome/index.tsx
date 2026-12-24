import Feather from '@expo/vector-icons/Feather';
import { Redirect, router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { Button, tap, Txt } from '@/components/ui';
import { WelcomeFrame } from '@/components/WelcomeFrame';
import { FITS } from '@/lib/catalog';
import { useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { goBack } from '@/lib/openTab';
import { useStore } from '@/lib/store';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import type { Fit } from '@/lib/types';

/**
 * Step 1: the clothing section outfits are built from; passed over when it was chosen before signing up. Always
 * asked before the quiz (`from`), with an earlier choice marked: its photos depend on it.
 */
export default function WelcomeFit() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const { from } = useLocalSearchParams<{ from?: string }>();
  const setProfile = useStore((s) => s.setProfile);
  const [fit, setFit] = useState<Fit>(() => useStore.getState().profile.fit);
  const [known] = useState(FITS.includes(fit));
  // the welcome screens are open before the intro is done (for its quiz), so the app can start here by mistake
  const introFirst = useStore((s) => !s.profile.onboarded) && !from;
  useEffect(() => {
    if (!from && !introFirst) track('taste_start');
  }, [from, introFirst]);
  if (introFirst) return <Redirect href="/onboarding" />;
  if (known && !from) return <Redirect href={{ pathname: '/welcome/cut', params: { short: '1' } }} />;

  const next = () => {
    setProfile({ fit });
    if (from) return router.replace({ pathname: '/welcome/quiz', params: { from } });
    track('taste_fit_done');
    router.push('/welcome/cut');
  };

  return (
    <WelcomeFrame
      step={from ? undefined : 1}
      part={0}
      onBack={from ? () => goBack(from) : undefined}
      title={t.tasteFitTitle}
      hint={t.tasteFitHint}
      footer={<Button label={t.next} disabled={!FITS.includes(fit)} onPress={next} />}>
      <View accessibilityRole="radiogroup" accessibilityLabel={t.tasteFitTitle} style={{ gap: 12 }}>
        {FITS.map((f) => {
          const on = f === fit;
          return (
            <Pressable
              key={f}
              accessibilityRole="radio"
              accessibilityState={{ checked: on }}
              aria-checked={on}
              onPress={() => {
                tap();
                setFit(f);
              }}
              style={({ pressed }) => [styles.option, on && styles.optionOn, pressed && !on && { opacity: 0.8 }]}>
              <Txt v="h2" style={{ flex: 1 }}>
                {t.fit[f]}
              </Txt>
              <View style={[styles.check, on && styles.checkOn]}>{on && <Feather name="check" size={16} color={C.accentInk} />}</View>
            </Pressable>
          );
        })}
      </View>
    </WelcomeFrame>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    option: {
      flexDirection: 'row',
      alignItems: 'center',
      minHeight: 84,
      paddingHorizontal: S.lg,
      borderRadius: R.panel,
      borderWidth: 2,
      borderColor: C.rule,
      backgroundColor: C.paper2,
    },
    optionOn: { borderColor: C.accent, backgroundColor: C.accentSoft },
    check: { width: 28, height: 28, borderRadius: 14, borderWidth: 1, borderColor: C.muted, alignItems: 'center', justifyContent: 'center' },
    checkOn: { backgroundColor: C.accent, borderColor: C.accent },
  }),
);
