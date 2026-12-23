import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';
import { BackHandler, Keyboard, Modal, Platform, StyleSheet, View } from 'react-native';
import Animated, { Easing, useAnimatedStyle, useReducedMotion, useSharedValue, withRepeat, withTiming } from 'react-native-reanimated';
import { FullWindowOverlay } from 'react-native-screens';

import { useLocale, useT } from '@/lib/i18n';
import { serviceText } from '@/lib/service';
import { openAnyway, useService } from '@/lib/serviceWatch';
import { S, useColors } from '@/lib/theme';
import { LogoMark } from './LogoMark';
import { Button, Txt } from './ui';

const BREATH_MS = 1100;

/**
 * Over the whole app while it is under maintenance or the server is out of reach: the grey logo breathing, with a line
 * of text. The app stays as it was underneath and comes back by itself (lib/serviceWatch.ts).
 */
export function ServiceScreen() {
  const kind = useService((s) => s.service.kind);
  const dismissed = useService((s) => s.dismissed);
  if (kind === 'ok' || (kind === 'down' && dismissed)) return null;
  // iOS can't open a Modal over a screen that is itself a modal (paywall, adding a piece): use a window above them all.
  if (Platform.OS === 'ios') {
    return (
      <FullWindowOverlay>
        <Page />
      </FullWindowOverlay>
    );
  }
  return (
    <Modal visible transparent animationType="fade" statusBarTranslucent navigationBarTranslucent onRequestClose={() => BackHandler.exitApp()}>
      <Page />
    </Modal>
  );
}

function Page() {
  const C = useColors();
  const t = useT();
  const locale = useLocale();
  const service = useService((s) => s.service);
  const still = useReducedMotion();
  const logo = useSharedValue(1);

  useEffect(() => Keyboard.dismiss(), []);
  useEffect(() => {
    if (still) return;
    logo.value = withRepeat(withTiming(0.3, { duration: BREATH_MS, easing: Easing.inOut(Easing.sin) }), -1, true);
  }, [still, logo]);
  const logoStyle = useAnimatedStyle(() => ({ opacity: logo.value }));

  return (
    <View testID="service-screen" accessibilityViewIsModal style={[styles.page, { backgroundColor: C.paper }]}>
      <StatusBar style={C.scheme === 'light' ? 'dark' : 'light'} />
      <Animated.View style={logoStyle} accessible accessibilityLabel="Sensea">
        <LogoMark width={64} color={C.muted} />
      </Animated.View>
      <Txt v="lead" accessibilityLiveRegion="polite" style={styles.text}>
        {serviceText(service, locale, { maintenance: t.serviceMaintenance, down: t.serviceDown })}
      </Txt>
      {service.kind === 'down' && <Button label={t.serviceOpenAnyway} kind="ghost" onPress={openAnyway} style={styles.button} />}
    </View>
  );
}

const styles = StyleSheet.create({
  page: { ...StyleSheet.absoluteFill, alignItems: 'center', justifyContent: 'center', paddingHorizontal: S.xl },
  text: { marginTop: S.xl, maxWidth: 300, textAlign: 'center' },
  button: { marginTop: S.xl },
});
