import { Image } from 'expo-image';
import { router } from 'expo-router';
import { StyleSheet, useWindowDimensions, View } from 'react-native';

import { Button, Panel, Txt } from '@/components/ui';
import { WelcomeFrame } from '@/components/WelcomeFrame';
import { useT } from '@/lib/i18n';
import { LOOK_PHOTOS } from '@/lib/lookPhotos';
import { goBack } from '@/lib/openTab';
import { openQuiz, QUIZ_STEP } from '@/lib/quizStore';
import { useStore } from '@/lib/store';
import { useColors } from '@/lib/theme';

const LOOKS = {
  womenswear: ['w-casual-cardigan', 'w-classic-trench', 'w-old-knit'],
  menswear: ['m-street-hoodie', 'm-old-knit', 'm-classic-coat'],
};

/** Step 2 (optional): the offer of the style quiz, with outfits of the chosen section. */
export default function WelcomeStyle() {
  const C = useColors();
  const t = useT();
  const { height } = useWindowDimensions();
  const looks = useStore((s) => LOOKS[s.profile.fit === 'menswear' ? 'menswear' : 'womenswear']);
  const taken = useStore((s) => !!s.profile.styleWeights);
  const goOn = () => router.push('/welcome/cut');
  const quiz = () => openQuiz(QUIZ_STEP);
  return (
    <WelcomeFrame
      step={2}
      onBack={() => goBack('/welcome?intro=1')}
      title={t.introStyleTitle}
      hint={t.introStyleBody}
      footer={
        <View style={{ gap: 10 }}>
          <Button kind="ghost" label={taken ? t.quizAgain : t.introStyleLater} onPress={taken ? quiz : goOn} />
          <Button label={taken ? t.next : t.introStyleGo} onPress={taken ? goOn : quiz} />
        </View>
      }>
      <Panel padded={false} style={[styles.looks, { height: Math.max(200, Math.min(340, height - 520)) }]}>
        {looks.map((k) => (
          <Image key={k} source={LOOK_PHOTOS[k]} style={styles.look} contentFit="cover" contentPosition="top" />
        ))}
      </Panel>
      <Txt v="smallSemi" color={C.accent} style={{ marginTop: 12 }}>
        {t.introStyleNote}
      </Txt>
    </WelcomeFrame>
  );
}

const styles = StyleSheet.create({
  looks: { flexDirection: 'row', overflow: 'hidden' },
  look: { flex: 1, height: '100%' },
});
