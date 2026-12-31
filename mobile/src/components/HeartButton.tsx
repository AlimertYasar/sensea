import * as Haptics from 'expo-haptics';
import { useState } from 'react';
import { Animated, Platform, Pressable } from 'react-native';
import { useReducedMotion } from 'react-native-reanimated';
import Svg, { Path } from 'react-native-svg';

import { HEART, useColors } from '@/lib/theme';

// Feather's heart outline, filled red when on, so it sits evenly beside the other Feather icons.
const D = 'M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z';

/** The result screen's heart: saved + liked. Grows a little and gives a light tap when filled. */
export function HeartButton({ on, onPress, label, color }: { on: boolean; onPress: () => void; label: string; color?: string }) {
  const C = useColors();
  const [scale] = useState(() => new Animated.Value(1));
  const still = useReducedMotion();
  const press = () => {
    if (Platform.OS !== 'web')
      (on ? Haptics.selectionAsync() : Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light)).catch(() => {});
    if (!on && !still) {
      scale.setValue(0.8);
      Animated.spring(scale, { toValue: 1, friction: 3, tension: 160, useNativeDriver: Platform.OS !== 'web' }).start();
    }
    onPress();
  };
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ selected: on }}
      aria-pressed={on}
      hitSlop={8}
      onPress={press}
      style={({ pressed }) => [{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }, pressed && { opacity: 0.7 }]}>
      <Animated.View style={{ transform: [{ scale: on ? Animated.multiply(scale, 1.08) : scale }] }}>
        <Svg width={22} height={22} viewBox="0 0 24 24" fill={on ? HEART : 'none'} stroke={on ? HEART : (color ?? C.text)} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
          <Path d={D} />
        </Svg>
      </Animated.View>
    </Pressable>
  );
}
