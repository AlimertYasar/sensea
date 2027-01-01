import {
  Blur,
  Canvas,
  FilterMode,
  Group,
  ImageShader,
  LinearGradient,
  MipmapMode,
  Paint,
  Path,
  Rect,
  Skia,
  vec,
} from '@shopify/react-native-skia';
import { useFocusEffect } from 'expo-router';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AppState, PixelRatio, useWindowDimensions, View, type ViewInstance } from 'react-native';
import { makeMutable, useAnimatedReaction, useReducedMotion, useSharedValue, withTiming, type SharedValue } from 'react-native-reanimated';

import { DIMMED, FRAME_MS, ribbonY, type Ribbon } from '@/lib/moodLight';
import { useColors, withAlpha } from '@/lib/theme';
import { useRibbons, type MoodLightProps } from './MoodLight.shared';

export type { MoodLightProps };

// This is drawn up to 30 times a second for as long as the screen is open, so what a frame costs is what warms the
// phone. Three things keep it cheap, and none of them can be seen: the grain is a picture made once (working out the
// noise again for every pixel was almost half of a frame), all ribbons share one blur instead of having one each, and
// the light melts into the page by painting the page over it instead of through a mask and its extra layers.

const GRAIN = 160;
let grainTile: ReturnType<typeof makeGrain> | undefined;
function makeGrain() {
  const k = PixelRatio.get();
  const surface = Skia.Surface.Make(Math.round(GRAIN * k), Math.round(GRAIN * k));
  if (!surface) return null;
  const canvas = surface.getCanvas();
  const paint = Skia.Paint();
  paint.setShader(Skia.Shader.MakeFractalNoise(0.9, 0.9, 2, 11, GRAIN, GRAIN)); // tiles without a seam
  canvas.scale(k, k);
  canvas.drawRect(Skia.XYWHRect(0, 0, GRAIN, GRAIN), paint);
  surface.flush();
  return surface.makeImageSnapshot();
}
/** A tile of grey noise, made once for all lights. */
const grain = () => (grainTile === undefined ? (grainTile = makeGrain()) : grainTile);

/** Is any of it inside the window? Looked up once a second while the light runs, so it rests when scrolled away. */
function useInWindow(watching: boolean) {
  const ref = useRef<ViewInstance>(null);
  const { height } = useWindowDimensions();
  const [inside, setInside] = useState(true);
  useEffect(() => {
    if (!watching) return;
    const look = () => ref.current?.measureInWindow((_x, y, _w, h) => setInside(!h || (y < height && y + h > 0)));
    const id = setInterval(look, 1000);
    return () => clearInterval(id);
  }, [watching, height]);
  return [ref, inside] as const;
}

/**
 * The feeling drawn as light (native, Skia): a night-blue sky with each feeling's ribbons moving very slowly over it.
 * 30 fps at most, stopped while the screen is out of view, the light is scrolled away or the app is in the background,
 * a single still frame when Reduce Motion is on. Hidden from screen readers: it only decorates.
 */
export function MoodLight(props: MoodLightProps) {
  const { pick = null, fourLayer = false, transparent = false, noGrain = false, height, fadeTo, solid, animate = true, paused = false, radius = 0, style } = props;
  const C = useColors();
  const [w, setW] = useState(0);
  const h = height;
  const ribbons = useRibbons(props);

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

  const watching = animate && !paused && !reduced && focused && appActive && w > 0;
  const [box, inside] = useInWindow(watching);
  const running = watching && inside;
  const t = useSharedValue(0);
  const at = useRef(0);
  // A plain timer, not useFrameCallback: that one wakes the UI thread and holds the screen at 120 Hz to skip 3 of 4 frames.
  useEffect(() => {
    if (!running) return;
    let last = Date.now();
    const id = setInterval(() => {
      const now = Date.now();
      at.current += Math.max(0, Math.min(now - last, 100));
      last = now;
      t.set(at.current);
    }, FRAME_MS);
    return () => clearInterval(id);
  }, [running, t]);

  const fade = !!fadeTo;
  const sky = fade ? [C.nightTop, C.nightLow, fadeTo!] : [C.nightTop, C.nightLow];
  const tile = !noGrain && w > 0 ? grain() : null;

  return (
    <View
      ref={box}
      collapsable={false}
      style={[{ height, borderRadius: radius, overflow: 'hidden', backgroundColor: fade || transparent ? 'transparent' : C.nightTop }, style]}
      onLayout={(e) => setW(e.nativeEvent.layout.width)}
      pointerEvents="none"
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants">
      {w > 0 && (
        <Canvas style={{ width: w, height: h }}>
          {!transparent && (
            <Rect x={0} y={0} width={w} height={h}>
              <LinearGradient start={vec(0, 0)} end={vec(0, h)} colors={sky} positions={fade ? [0, solid ?? 0.78, 1] : [0, 1]} />
            </Rect>
          )}
          <Ribbons ribbons={ribbons} w={w} h={h} t={t} fourLayer={fourLayer} pick={pick} instant={reduced || !animate} />
          {tile && (
            <Rect x={0} y={0} width={w} height={h} blendMode="softLight" opacity={0.45}>
              <ImageShader
                image={tile}
                tx="repeat"
                ty="repeat"
                fit="fill"
                rect={{ x: 0, y: 0, width: GRAIN, height: GRAIN }}
                sampling={{ filter: FilterMode.Nearest, mipmap: MipmapMode.None }}
              />
            </Rect>
          )}
          {fadeTo && (
            <Rect x={0} y={0} width={w} height={h}>
              <LinearGradient
                start={vec(0, 0)}
                end={vec(0, h)}
                colors={[withAlpha(fadeTo, 0), withAlpha(fadeTo, 0), fadeTo]}
                positions={[0, solid ?? 0.66, 1]}
              />
            </Rect>
          )}
        </Canvas>
      )}
    </View>
  );
}

const STEP = 20; // px between the points of a ribbon; the curve through them is smooth

/** The ribbons: each a wide faint haze and a thin bright line, with one soft glow under all the lines (or 4 additive strokes when `fourLayer`). */
function Ribbons({
  ribbons,
  w,
  h,
  t,
  fourLayer,
  pick,
  instant,
}: {
  ribbons: Ribbon[];
  w: number;
  h: number;
  t: SharedValue<number>;
  fourLayer: boolean;
  pick: string | null;
  instant: boolean;
}) {
  const paths = useMemo(() => ribbons.map(() => makeMutable(Skia.Path.Make())), [ribbons]);
  // Not Skia's usePathValue: it listens to the path it writes itself, so it runs again on every screen refresh for as
  // long as the app is open, even while the light is stopped. This one runs only when `t` moves.
  useAnimatedReaction(
    () => t.value,
    (now) => {
      const b = Skia.PathBuilder.Make();
      ribbons.forEach((r, i) => {
        let px = -2 * STEP;
        let py = ribbonY(r, px / w, now) * h;
        b.reset();
        b.moveTo(px, py);
        for (let x = -STEP; x <= w + 2 * STEP; x += STEP) {
          const y = ribbonY(r, x / w, now) * h;
          b.quadTo(px, py, (px + x) / 2, (py + y) / 2);
          px = x;
          py = y;
        }
        paths[i].value = b.build();
      });
    },
    [ribbons, paths, w, h, t],
  );
  // one brightness per feeling: picking one only changes these, never the paths
  const dims = useMemo(() => new Map(ribbons.map((r) => [r.group ?? '', makeMutable(1)])), [ribbons]);
  useEffect(() => {
    dims.forEach((dim, group) => {
      const to = pick === null || pick === group ? 1 : DIMMED;
      dim.set(instant ? to : withTiming(to, { duration: 220 }));
    });
  }, [dims, pick, instant]);
  if (fourLayer) {
    return (
      <Group>
        {ribbons.map((r, i) => (
          <Group key={i} opacity={dims.get(r.group ?? '')}>
            <Path path={paths[i]} style="stroke" strokeWidth={r.haze} strokeCap="round" color={r.color} opacity={0.05 * r.alpha} blendMode="plus" />
            <Path path={paths[i]} style="stroke" strokeWidth={r.haze * 0.4} strokeCap="round" color={r.color} opacity={0.07 * r.alpha} blendMode="plus" />
            <Path path={paths[i]} style="stroke" strokeWidth={r.width * 3.2} strokeCap="round" color={r.color} opacity={0.18 * r.alpha} blendMode="plus" />
            <Path path={paths[i]} style="stroke" strokeWidth={r.width} strokeCap="round" color={r.color} opacity={r.alpha} blendMode="plus" />
          </Group>
        ))}
      </Group>
    );
  }
  const lines = ribbons.map((r, i) => (
    <Path key={i} path={paths[i]} style="stroke" strokeWidth={r.width} strokeCap="round" color={r.color} opacity={r.alpha} blendMode="plus" />
  ));
  return (
    <Group>
      {ribbons.map((r, i) => (
        <Path key={i} path={paths[i]} style="stroke" strokeWidth={r.haze} strokeCap="round" color={r.color} opacity={0.06 * r.alpha} blendMode="plus" />
      ))}
      <Group
        layer={
          <Paint blendMode="plus">
            <Blur blur={7} />
          </Paint>
        }>
        {lines}
      </Group>
      {lines}
    </Group>
  );
}
