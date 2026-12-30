import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import { Button, Chip, Panel, Txt } from '@/components/ui';
import { WelcomeFrame } from '@/components/WelcomeFrame';
import { useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { goBack } from '@/lib/openTab';
import { FAMILY_SWATCH, type Family } from '@/lib/prefs';
import { useStore } from '@/lib/store';
import { womensOnly } from '@/lib/styleQuiz';
import { S } from '@/lib/theme';

// The pieces and colours people most often rule out; the full lists are under Settings (settings/avoid).
const TYPES = ['skirt', 'dress', 'heels', 'shorts', 'cap', 'beanie', 'tank', 'hoodie', 'joggers', 'jeans', 'shirt', 'blazer', 'sandals', 'boots', 'necklace', 'scarf'];
const COLORS: Family[] = ['yellow', 'orange', 'pink', 'red', 'green', 'purple', 'brown', 'white', 'black'];

const flip = (list: string[], v: string) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);

/** After signing up (optional): what never to suggest; `short` = everything else was answered before that.
 * The same lists as Settings > "Önerilmeyecekler" (avoidTypes, avoidColors). */
export default function WelcomeAvoid() {
  const t = useT();
  const { short } = useLocalSearchParams<{ short?: string }>();
  const fit = useStore((s) => s.profile.fit);
  const setProfile = useStore((s) => s.setProfile);
  const [types, setTypes] = useState<string[]>(() => useStore.getState().profile.avoidTypes);
  const [colors, setColors] = useState<string[]>(() => useStore.getState().profile.avoidColors);
  const next = () => {
    setProfile({ avoidTypes: types, avoidColors: colors });
    track('taste_avoid_done');
    router.push('/welcome/ready');
  };
  const offered = TYPES.filter((g) => fit !== 'menswear' || !womensOnly(g));
  return (
    <WelcomeFrame
      step={short ? 1 : 4}
      of={short ? 1 : 4}
      onBack={short ? undefined : () => goBack('/welcome/cut')}
      skip={{ label: t.tasteSkip, onPress: () => router.push('/welcome/ready') }}
      title={t.dislikeTitle}
      hint={t.dislikeHint}
      footer={<Button label={t.next} onPress={next} />}>
      <Panel style={{ gap: S.lg }}>
        <View>
          <Txt v="title" accessibilityRole="header">
            {t.avoidTypes}
          </Txt>
          <View style={styles.chips}>
            {offered.map((g) => (
              <Chip key={g} label={t.garment[g]} selected={types.includes(g)} onPress={() => setTypes(flip(types, g))} />
            ))}
          </View>
        </View>
        <View>
          <Txt v="title" accessibilityRole="header">
            {t.avoidColors}
          </Txt>
          <View style={styles.chips}>
            {COLORS.map((c) => (
              <Chip key={c} swatch={FAMILY_SWATCH[c]} label={t.colorNames[c]} selected={colors.includes(c)} onPress={() => setColors(flip(colors, c))} />
            ))}
          </View>
        </View>
      </Panel>
    </WelcomeFrame>
  );
}

const styles = StyleSheet.create({ chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md } });
