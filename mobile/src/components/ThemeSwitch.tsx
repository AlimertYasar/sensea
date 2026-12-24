import Feather from '@expo/vector-icons/Feather';
import { useEffect } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import Animated, { Easing, useAnimatedStyle, useReducedMotion, useSharedValue, withTiming } from 'react-native-reanimated';

import { useT } from '@/lib/i18n';
import { useStore } from '@/lib/store';
import { makeStyles, useColors } from '@/lib/theme';
import { tap } from './ui';

const ICON = 18;

/**
 * Sun by day, moon by night; a tap turns one into the other and changes the theme.
 * Same setting as Profile > Appearance, which can also go back to following the phone.
 */
export function ThemeSwitch({ night }: { night?: boolean }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const still = useReducedMotion();
  const setProfile = useStore((s) => s.setProfile);
  const dark = C.scheme === 'dark';
  const turn = useSharedValue(dark ? 1 : 0); // 0 = sun, 1 = moon

  useEffect(() => {
    const to = dark ? 1 : 0;
    turn.set(still ? to : withTiming(to, { duration: 420, easing: Easing.inOut(Easing.cubic) }));
  }, [dark, still, turn]);

  const sun = useAnimatedStyle(() => {
    const p = turn.get();
    return { opacity: 1 - p, transform: [{ rotate: `${p * 120}deg` }, { scale: 1 - p * 0.7 }] };
  });
  const moon = useAnimatedStyle(() => {
    const p = turn.get();
    return { opacity: p, transform: [{ rotate: `${(p - 1) * 120}deg` }, { scale: 0.3 + p * 0.7 }] };
  });
  const color = night ? C.nightInk : C.text;

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={dark ? t.themeToLight : t.themeToDark}
      onPress={() => {
        tap();
        setProfile({ appearance: dark ? 'light' : 'dark' });
      }}
      style={({ pressed }) => [styles.hit, pressed && { opacity: 0.6 }]}>
      <View style={[styles.chip, night && styles.chipNight]}>
        <Animated.View style={[styles.icon, sun]}>
          <Feather name="sun" size={ICON} color={color} />
        </Animated.View>
        <Animated.View style={[styles.icon, moon]}>
          <Feather name="moon" size={ICON} color={color} />
        </Animated.View>
      </View>
    </Pressable>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    hit: { width: 44, height: 44, marginHorizontal: -4, alignItems: 'center', justifyContent: 'center' },
    chip: { width: 36, height: 36, borderRadius: 18, backgroundColor: C.surface },
    chipNight: { backgroundColor: C.nightTop, borderWidth: 1, borderColor: C.nightMuted },
    icon: { ...StyleSheet.absoluteFill, alignItems: 'center', justifyContent: 'center' },
  }),
);
