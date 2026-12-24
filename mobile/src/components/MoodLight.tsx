import {
  BlurMask,
  Canvas,
  FractalNoise,
  Group,
  LinearGradient,
  Mask,
  Path,
  Rect,
  usePathValue,
  vec,
} from '@shopify/react-native-skia';
import { useFocusEffect } from 'expo-router';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { AppState, View } from 'react-native';
import { useFrameCallback, useReducedMotion, useSharedValue, type SharedValue } from 'react-native-reanimated';

import { buildRibbons, frameDue, ribbonY, type Ribbon } from '@/lib/moodLight';
import { useColors } from '@/lib/theme';
import { moodColors, type MoodLightProps } from './MoodLight.shared';

export type { MoodLightProps };

/**
 * The feeling drawn as light (native, Skia): a night-blue sky with each feeling's ribbons moving very slowly over it.
 * Capped at 30 fps, stopped while the screen is out of view or the app is in the background, a single still frame
 * when Reduce Motion is on. Hidden from screen readers: it only decorates.
 */
export function MoodLight({ moods, seed, horizon = 0.62, height, fadeTo, solid, animate = true, paused = false, radius = 0, style }: MoodLightProps) {
  const C = useColors();
  const [w, setW] = useState(0);
  const h = height;
  const ribbons = useMemo(() => buildRibbons(moodColors(moods), seed, horizon), [moods, seed, horizon]);

  const reduced = useReducedMotion();
  const [focused, setFocused] = useState(true);
  const [appActive, setAppActive] = useState(AppState.currentState === 'active');
  useFocusEffect(
    useCallback(() => {
      setFocused(true);
      return () => setFocused(false);
    }, []),
  );
  useEffect(() => {
    const sub = AppState.addEventListener('change', (s) => setAppActive(s === 'active'));
    return () => sub.remove();
  }, []);

  const t = useSharedValue(0);
  const last = useSharedValue(-1000);
  const clock = useFrameCallback((info) => {
    'worklet';
    if (!frameDue(last.value, info.timeSinceFirstFrame)) return;
    last.value = info.timeSinceFirstFrame;
    t.value += 1000 / 30;
  }, false);
  const running = animate && !paused && !reduced && focused && appActive && w > 0;
  useEffect(() => {
    clock.setActive(running);
  }, [clock, running]);

  const fade = !!fadeTo;
  const sky = fade ? [C.nightTop, C.nightLow, fadeTo!] : [C.nightTop, C.nightLow];
  // the sky, the ribbons added onto it, and the grain blended over both, all in one layer so the fade mask
  // melts everything into the page together
  const light = (
    <Group>
      <Rect x={0} y={0} width={w} height={h}>
        <LinearGradient start={vec(0, 0)} end={vec(0, h)} colors={sky} positions={fade ? [0, solid ?? 0.78, 1] : [0, 1]} />
      </Rect>
      <Group blendMode="plus">
        {ribbons.map((r, i) => (
          <RibbonPath key={i} r={r} w={w} h={h} t={t} />
        ))}
      </Group>
      <Group blendMode="softLight" opacity={0.45}>
        <Rect x={0} y={0} width={w} height={h}>
          <FractalNoise freqX={0.9} freqY={0.9} octaves={2} seed={seed % 97} />
        </Rect>
      </Group>
    </Group>
  );

  return (
    <View
      style={[{ height, borderRadius: radius, overflow: 'hidden', backgroundColor: fade ? 'transparent' : C.nightTop }, style]}
      onLayout={(e) => setW(e.nativeEvent.layout.width)}
      pointerEvents="none"
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants">
      {w > 0 && (
        <Canvas style={{ width: w, height: h }}>
          {fade ? (
            <Mask
              mask={
                <Rect x={0} y={0} width={w} height={h}>
                  <LinearGradient start={vec(0, 0)} end={vec(0, h)} colors={[C.nightInk, C.nightInk, 'transparent']} positions={[0, solid ?? 0.66, 1]} />
                </Rect>
              }>
              {light}
            </Mask>
          ) : (
            light
          )}
        </Canvas>
      )}
    </View>
  );
}

/** One ribbon: a wide faint haze and a thin bright line with a soft glow, redrawn from the shared clock. */
function RibbonPath({ r, w, h, t }: { r: Ribbon; w: number; h: number; t: SharedValue<number> }) {
  const path = usePathValue((b) => {
    'worklet';
    for (let x = -20; x <= w + 20; x += 8) {
      const y = ribbonY(r, w > 0 ? x / w : 0, t.value) * h;
      if (x === -20) b.moveTo(x, y);
      else b.lineTo(x, y);
    }
  });
  return (
    <Group>
      <Path path={path} style="stroke" strokeWidth={r.haze} strokeCap="round" color={r.color} opacity={0.06 * r.alpha} />
      <Path path={path} style="stroke" strokeWidth={r.width} strokeCap="round" color={r.color} opacity={r.alpha}>
        <BlurMask blur={7} style="solid" />
      </Path>
    </Group>
  );
}
