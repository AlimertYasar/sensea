import { router } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { StyleSheet, useWindowDimensions, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { MoodLight } from '@/components/MoodLight';
import { Button, TopBar, Txt } from '@/components/ui';
import { useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { CALM_MOODS } from '@/lib/moodLight';
import { goBack } from '@/lib/openTab';
import { resetQuiz } from '@/lib/quizStore';
import { useStore } from '@/lib/store';
import { S, makeStyles, useColors } from '@/lib/theme';

/** The end of the welcome steps: a calm night and one button to the first outfit. */
export default function WelcomeReady() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const { height } = useWindowDimensions();
  const start = () => {
    useStore.getState().setProfile({ tasteDone: true });
    track('taste_done');
    resetQuiz();
    router.replace('/');
  };
  return (
    <View style={styles.night}>
      <StatusBar style="light" />
      <MoodLight moods={CALM_MOODS} seed={23} horizon={0.42} height={height} style={StyleSheet.absoluteFill} />
      <SafeAreaView style={styles.page} edges={['top', 'bottom']}>
        <TopBar tint={C.nightInk} onBack={() => goBack('/welcome/avoid')} />
        <View style={{ flex: 1 }} />
        <Txt v="mood" color={C.nightInk} accessibilityRole="header">
          {t.readyTitle}
        </Txt>
        <Txt v="lead" color={C.nightMuted} style={{ marginTop: S.md, marginBottom: S.xxl }}>
          {t.readyBody}
        </Txt>
        <Button label={t.readyCta} onPress={start} />
      </SafeAreaView>
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    night: { flex: 1, backgroundColor: C.nightLow, overflow: 'hidden' },
    page: { flex: 1, paddingHorizontal: S.gutter, paddingBottom: S.lg, width: '100%', maxWidth: 640, alignSelf: 'center' },
  }),
);
