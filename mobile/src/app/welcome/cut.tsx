import { router, useLocalSearchParams } from 'expo-router';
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

/** Step 2 (optional): how tight or loose they like tops and bottoms and, in the women's section, how much outfits show. `short` = the section was known, so this is the first step. */
export default function WelcomeCut() {
  const t = useT();
  const { short } = useLocalSearchParams<{ short?: string }>();
  const setProfile = useStore((s) => s.setProfile);
  const goOn = () => router.push({ pathname: '/welcome/avoid', params: short ? { short } : {} });
  const [value, setValue] = useState<FitPref>(() => useStore.getState().profile.fitPref);
  const women = useStore((s) => s.profile.fit === 'womenswear');
  const [coverage, setCoverage] = useState<Coverage | null>(() => useStore.getState().profile.coverage);
  const next = () => {
    setProfile({ fitPref: value, ...(women ? { coverage } : {}) });
    track('taste_fitpref_done');
    goOn();
  };
  return (
    <WelcomeFrame
      step={short ? 1 : 2}
      of={short ? 2 : 3}
      onBack={short ? undefined : () => goBack('/welcome')}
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
          <CoveragePicker value={coverage} onChange={setCoverage} />
        </Panel>
      ) : null}
    </WelcomeFrame>
  );
}

const styles = StyleSheet.create({
  coverage: { marginTop: S.md },
  tray: { height: 164, borderRadius: R.card - 6, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-evenly', marginBottom: S.md },
});
