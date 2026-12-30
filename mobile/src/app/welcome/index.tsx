import { Redirect, router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';

import { ChoiceList } from '@/components/ChoiceList';
import { Button } from '@/components/ui';
import { WelcomeFrame } from '@/components/WelcomeFrame';
import { FITS } from '@/lib/catalog';
import { useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { goBack } from '@/lib/openTab';
import { goToQuizStep } from '@/lib/quizStore';
import { useStore } from '@/lib/store';
import type { Fit } from '@/lib/types';

/**
 * Step 1: the clothing section outfits are built from. It comes from the intro (`intro`) or, for an account that skipped
 * the intro, after signing up; chosen before signing up, only the last step is left. Always asked before a quiz from the
 * settings (`from`), with an earlier choice marked: its photos depend on it.
 */
export default function WelcomeFit() {
  const t = useT();
  const { from, intro } = useLocalSearchParams<{ from?: string; intro?: string }>();
  const setProfile = useStore((s) => s.setProfile);
  const [fit, setFit] = useState<Fit>(() => useStore.getState().profile.fit);
  const [known] = useState(FITS.includes(fit));
  // the welcome screens are open before the intro is done, so the app can start here by mistake
  const introFirst = useStore((s) => !s.profile.onboarded) && !from && !intro;
  useEffect(() => {
    if (!from && !introFirst) track('taste_start');
  }, [from, introFirst]);
  if (introFirst) return <Redirect href="/onboarding" />;
  if (known && !from && !intro) return <Redirect href={{ pathname: '/welcome/avoid', params: { short: '1' } }} />;

  const next = () => {
    setProfile({ fit });
    if (from) return router.replace({ pathname: '/welcome/quiz', params: { from } });
    track('taste_fit_done');
    goToQuizStep();
  };

  return (
    <WelcomeFrame
      step={from ? undefined : 1}
      part={from ? 0 : 1}
      switches={!from}
      onBack={from ? () => goBack(from) : intro ? () => goBack('/onboarding') : undefined}
      title={t.tasteFitTitle}
      hint={t.tasteFitHint}
      footer={<Button label={t.next} disabled={!FITS.includes(fit)} onPress={next} />}>
      <ChoiceList label={t.tasteFitTitle} options={FITS.map((f) => ({ key: f, label: t.fit[f] }))} value={fit} onChange={setFit} />
    </WelcomeFrame>
  );
}
