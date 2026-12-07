import React from 'react';
import { StyleSheet, View, type ViewStyle } from 'react-native';
import Animated, { FadeIn } from 'react-native-reanimated';

import { EMOTION_COLOR } from '@/lib/catalog';
import type { EmotionKey } from '@/lib/types';

// The signature visual: the emotion mix as flat colour fields, each as wide as its share.
// No gradients or blur — colour is data.

interface Props {
  emotions: { key: EmotionKey; score: number }[];
  /** kept for call-site compatibility (the old swatch was randomised per entry) */
  seed?: string;
  height?: number;
  radius?: number;
  style?: ViewStyle;
  animate?: boolean;
  /** 'row' = side by side (default), 'column' = stacked */
  direction?: 'row' | 'column';
  children?: React.ReactNode;
}

export function MoodSwatch({ emotions, height = 220, radius = 0, style, animate, direction = 'row', children }: Props) {
  const parts = emotions.filter((e) => e.score >= 0.04).slice(0, 5);
  const total = parts.reduce((a, e) => a + e.score, 0) || 1;
  const Wrap = animate ? Animated.View : View;
  return (
    <Wrap
      {...(animate ? { entering: FadeIn.duration(400) } : {})}
      style={[{ height, borderRadius: radius, overflow: 'hidden', flexDirection: direction }, style]}
      accessibilityElementsHidden={!children}
      importantForAccessibility={children ? 'auto' : 'no-hide-descendants'}>
      {parts.map((e) => (
        <View key={e.key} style={{ flex: e.score / total, backgroundColor: EMOTION_COLOR[e.key] }} />
      ))}
      {children && <View style={StyleSheet.absoluteFill}>{children}</View>}
    </Wrap>
  );
}
