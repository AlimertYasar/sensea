import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';
import { StyleSheet } from 'react-native';
import Animated, { Easing, useAnimatedStyle, useReducedMotion, useSharedValue, withRepeat, withTiming } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { LAUNCH_FADE_MS, PAGE_BREATH_MS, useLaunch } from '@/lib/launch';
import { useColors } from '@/lib/theme';
import { LogoMark } from './LogoMark';
import { menuHeight } from './TabBar';

/** Second step of opening the app: an empty page with a small grey logo breathing, above the bottom menu (see lib/launch.ts). */
export function PageLoader() {
  const phase = useLaunch((s) => s.phase);
  return phase === 'done' ? null : <Loader leaving={phase === 'leaving'} night={phase === 'night'} />;
}

function Loader({ leaving, night }: { leaving: boolean; night: boolean }) {
  const C = useColors();
  const insets = useSafeAreaInsets();
  const still = useReducedMotion();
  const logo = useSharedValue(1);
  const page = useSharedValue(1);

  useEffect(() => {
    if (still || night) return;
    logo.value = withRepeat(withTiming(0.3, { duration: PAGE_BREATH_MS, easing: Easing.inOut(Easing.sin) }), -1, true);
  }, [still, night, logo]);
  useEffect(() => {
    if (leaving) page.value = withTiming(0, { duration: LAUNCH_FADE_MS });
  }, [leaving, page]);

  const logoStyle = useAnimatedStyle(() => ({ opacity: logo.value }));
  const pageStyle = useAnimatedStyle(() => ({ opacity: page.value }));

  return (
    <Animated.View
      testID="page-loader"
      accessible
      accessibilityLabel="Sensea"
      pointerEvents={leaving ? 'none' : 'auto'}
      // the menu takes its height from the page: push the logo down by half of it, to the middle of the whole screen
      style={[styles.page, { backgroundColor: C.paper, paddingTop: menuHeight(insets.bottom) }, pageStyle]}>
      {!night && <StatusBar style={C.scheme === 'light' ? 'dark' : 'light'} />}
      <Animated.View style={logoStyle}>
        <LogoMark width={48} color={C.muted} />
      </Animated.View>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  page: { ...StyleSheet.absoluteFill, zIndex: 50, alignItems: 'center', justifyContent: 'center' },
});
