import { router } from 'expo-router';
import { useState } from 'react';

import { ChoiceList } from '@/components/ChoiceList';
import { Button } from '@/components/ui';
import { WelcomeFrame } from '@/components/WelcomeFrame';
import { AGE_RANGES } from '@/lib/catalog';
import { useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { goBack } from '@/lib/openTab';
import { useStore } from '@/lib/store';
import type { AgeRange } from '@/lib/types';

/** Step 2: the age range, never a birth date. Can be skipped; skipping also takes an earlier answer back. */
export default function WelcomeAge() {
  const t = useT();
  const setProfile = useStore((s) => s.setProfile);
  const [age, setAge] = useState<AgeRange | null>(() => useStore.getState().profile.ageRange);
  const goOn = (ageRange: AgeRange | null) => {
    setProfile({ ageRange });
    if (ageRange) track('taste_age_done');
    router.push('/welcome/style');
  };
  return (
    <WelcomeFrame
      step={2}
      onBack={() => goBack('/welcome?intro=1')}
      skip={{
        label: t.tasteSkip,
        onPress: () => {
          setAge(null);
          goOn(null);
        },
      }}
      title={t.tasteAgeTitle}
      hint={t.tasteAgeHint}
      footer={<Button label={t.next} disabled={!age} onPress={() => goOn(age)} />}>
      <ChoiceList label={t.tasteAgeTitle} options={AGE_RANGES.map((a) => ({ key: a, label: t.ageRange[a] }))} value={age} onChange={setAge} />
    </WelcomeFrame>
  );
}
