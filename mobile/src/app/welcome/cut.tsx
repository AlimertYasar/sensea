import { router } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import { CoveragePicker } from '@/components/CoveragePicker';
import { CutPicker } from '@/components/CutPicker';
import { Garment } from '@/components/garments';
import { Tray } from '@/components/Tray';
import { Button, Panel } from '@/components/ui';
import { WelcomeFrame } from '@/components/WelcomeFrame';
import { useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { goBack } from '@/lib/openTab';
import { useStore } from '@/lib/store';
import { R, S } from '@/lib/theme';
import type { Coverage, Cut, FitPref } from '@/lib/types';

/** The example pieces get narrower or wider with the choice. */
const WIDTH: Record<Cut, number> = { slim: 0.82, regular: 1, relaxed: 1.2 };
const widthOf = (c: Cut | null) => (c ? WIDTH[c] : 1);

/** Step 4 (optional): how tight or loose they like tops and bottoms and, in the women's section, how much outfits show. */
export default function WelcomeCut() {
  const t = useT();
  const setProfile = useStore((s) => s.setProfile);
  // before signing up the day set-up comes next; an account that skipped the intro goes on to what never to suggest
  const goOn = () => router.push(useStore.getState().profile.onboarded ? '/welcome/avoid' : '/welcome/day');
  const [value, setValue] = useState<FitPref>(() => useStore.getState().profile.fitPref);
  const women = useStore((s) => s.profile.fit === 'womenswear');
  const young = useStore((s) => s.profile.ageRange === '13-17');
  const [coverage, setCoverage] = useState<Coverage | null>(() => useStore.getState().profile.coverage);
  const next = () => {
    setProfile({ fitPref: value, ...(women ? { coverage } : {}) });
    track('taste_fitpref_done');
    goOn();
  };
  return (
    <WelcomeFrame
      step={4}
      onBack={() => goBack('/welcome/style')}
      skip={{ label: t.tasteSkip, onPress: goOn }}
      title={t.cutTitle}
      hint={t.cutHint}
      footer={<Button label={t.next} onPress={next} />}>
      <Panel>
        <Tray style={styles.tray}>
          <View style={{ transform: [{ scaleX: widthOf(value.top) }] }}>
            <Garment type="tshirt" color="#D9D0BF" size={128} tight />
          </View>
          <View style={{ transform: [{ scaleX: widthOf(value.bottom) }] }}>
            <Garment type="trousers" color="#5B5F66" size={136} tight />
          </View>
        </Tray>
        <CutPicker value={value} onChange={setValue} />
      </Panel>
      {women ? (
        <Panel style={styles.coverage}>
          <CoveragePicker young={young} value={coverage} onChange={setCoverage} />
        </Panel>
      ) : null}
    </WelcomeFrame>
  );
}

const styles = StyleSheet.create({
  coverage: { marginTop: S.md },
  tray: { height: 164, borderRadius: R.card - 6, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-evenly', marginBottom: S.md },
});
