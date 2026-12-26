import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import { useCallback, useEffect, useState } from 'react';
import { StyleSheet } from 'react-native';
import Animated, { Easing, useAnimatedStyle, useReducedMotion, useSharedValue, withRepeat, withTiming } from 'react-native-reanimated';

import { LAUNCH_BREATH_MS, LAUNCH_FADE_MS, LAUNCH_MIN_MS } from '@/lib/launch';
import { DARK } from '@/lib/theme';
import { LogoMark } from './LogoMark';

const OPENED = Date.now();
// Same size and place as the native splash (app.json: 120dp image, the waves fill 632/819 of it), so the hand-over is unseen.
const MARK_W = (120 * 632) / 819.2;

/** Takes over from the native splash with the logo breathing, and fades out once the app is `ready`. (Web: LaunchScreen.web.tsx) */
export function LaunchScreen({ ready }: { ready: boolean }) {
  const [gone, setGone] = useState(false);
  const close = useCallback(() => setGone(true), []); // the same one every time: a new one would restart the fade
  return gone ? null : <Night ready={ready} onGone={close} />;
}

/** On its own, so that it unmounts: that is what ends the breathing. Hidden only, it kept the phone busy at 120 Hz. */
function Night({ ready, onGone }: { ready: boolean; onGone: () => void }) {
  const still = useReducedMotion();
  const logo = useSharedValue(1);
  const night = useSharedValue(1);

  useEffect(() => {
    if (still) return;
    logo.value = withRepeat(withTiming(0.25, { duration: LAUNCH_BREATH_MS, easing: Easing.inOut(Easing.sin) }), -1, true);
  }, [still, logo]);

  useEffect(() => {
    if (!ready) return;
    const wait = Math.max(0, LAUNCH_MIN_MS - (Date.now() - OPENED));
    const fade = setTimeout(() => {
      night.value = withTiming(0, { duration: LAUNCH_FADE_MS });
    }, wait);
    const end = setTimeout(onGone, wait + LAUNCH_FADE_MS + 50);
    return () => {
      clearTimeout(fade);
      clearTimeout(end);
    };
  }, [ready, night, onGone]);

  const logoStyle = useAnimatedStyle(() => ({ opacity: logo.value }));
  const nightStyle = useAnimatedStyle(() => ({ opacity: night.value }));

  return (
    <Animated.View
      onLayout={() => {
        SplashScreen.hideAsync().catch(() => {});
      }}
      accessible
      accessibilityLabel="Sensea"
      style={[styles.night, nightStyle]}>
      <StatusBar style="light" />
      <Animated.View style={logoStyle}>
        <LogoMark width={MARK_W} />
      </Animated.View>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  night: { ...StyleSheet.absoluteFill, zIndex: 100, backgroundColor: DARK.nightTop, alignItems: 'center', justifyContent: 'center' },
});
