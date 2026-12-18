import React, { useId } from 'react';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import Svg, { Defs, RadialGradient, Rect, Stop } from 'react-native-svg';

import { useColors } from '@/lib/theme';

/**
 * The surface drawn pieces lie on: a radial light at the top (trayHi) fading to trayLo,
 * like `radial-gradient(120% 90% at 50% 20%, hi, lo)`. Follows the theme.
 */
export function Tray({ style, children }: { style?: StyleProp<ViewStyle>; children?: React.ReactNode }) {
  const C = useColors();
  const id = `tray${useId().replace(/[^a-z0-9]/gi, '')}`;
  return (
    <View style={[styles.tray, { backgroundColor: C.trayLo }, style]}>
      <Svg style={StyleSheet.absoluteFill} width="100%" height="100%" viewBox="0 0 100 100" preserveAspectRatio="none" pointerEvents="none">
        <Defs>
          <RadialGradient id={id} gradientUnits="userSpaceOnUse" cx={50} cy={20} r={120} gradientTransform="translate(50 20) scale(1 0.75) translate(-50 -20)">
            <Stop offset="0" stopColor={C.trayHi} />
            <Stop offset="1" stopColor={C.trayLo} />
          </RadialGradient>
        </Defs>
        <Rect x={0} y={0} width={100} height={100} fill={`url(#${id})`} />
      </Svg>
      {children}
    </View>
  );
}

const styles = StyleSheet.create({ tray: { overflow: 'hidden' } });
