import { router } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';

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
import type { Cut, FitPref } from '@/lib/types';

/** The example pieces get narrower or wider with the choice. */
const WIDTH: Record<Cut, number> = { slim: 0.82, regular: 1, relaxed: 1.2 };
const widthOf = (c: Cut | null) => (c ? WIDTH[c] : 1);

/** Step 3 (optional): how tight or loose they like tops and bottoms. */
export default function WelcomeCut() {
  const t = useT();
  const setProfile = useStore((s) => s.setProfile);
  const [value, setValue] = useState<FitPref>(() => useStore.getState().profile.fitPref);
  const next = () => {
    setProfile({ fitPref: value });
    track('taste_fitpref_done');
    router.push('/welcome/avoid');
  };
  return (
    <WelcomeFrame
      step={3}
      onBack={() => goBack('/welcome/quiz')}
      skip={{ label: t.tasteSkip, onPress: () => router.push('/welcome/avoid') }}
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
    </WelcomeFrame>
  );
}

const styles = StyleSheet.create({
  tray: { height: 164, borderRadius: R.card - 6, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-evenly', marginBottom: S.md },
});
