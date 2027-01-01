import { useIsFocused } from 'expo-router';
import { useEffect, useRef } from 'react';
import { View } from 'react-native';

import { DIMMED, frameDue, ribbonY, type Ribbon } from '@/lib/moodLight';
import { useColors } from '@/lib/theme';
import { useRibbons, type MoodLightProps } from './MoodLight.shared';

export type { MoodLightProps };

// Web: the same light drawn with the browser's own 2D canvas. Skia on the web needs CanvasKit (about 7 MB of
// WebAssembly, 2.9 MB gzipped) before the first frame; the canvas costs nothing and draws the same ribbons.

let grainUrl: string | null = null;
/** A 160px tile of grey noise, made once. */
function grain() {
  if (grainUrl || typeof document === 'undefined') return grainUrl;
  const g = document.createElement('canvas');
  g.width = g.height = 160;
  const gx = g.getContext('2d');
  if (!gx) return null;
  const img = gx.createImageData(160, 160);
  for (let i = 0; i < img.data.length; i += 4) {
    const v = Math.random() * 255;
    img.data[i] = img.data[i + 1] = img.data[i + 2] = v;
    img.data[i + 3] = 255;
  }
  gx.putImageData(img, 0, 0);
  grainUrl = g.toDataURL();
  return grainUrl;
}

// The glow is soft, so it is drawn at a quarter of the size and stretched: 1/64 of the pixels on a sharp screen.
const SOFT = 0.25;

/** Moves each group's brightness toward what `pick` asks for; `part` = how much of the way (1 = all of it). */
function ease(dims: Map<string, number>, ribbons: Ribbon[], pick: string | null, part: number) {
  for (const group of new Set(ribbons.map((r) => r.group ?? ''))) {
    const now = dims.get(group) ?? 1;
    dims.set(group, now + ((pick === null || pick === group ? 1 : DIMMED) - now) * part);
  }
}

function trace(ctx: CanvasRenderingContext2D, r: Ribbon, w: number, h: number, t: number) {
  ctx.beginPath();
  for (let x = -20; x <= w + 20; x += 8) {
    const y = ribbonY(r, x / w, t) * h;
    if (x === -20) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
}

function draw(ctx: CanvasRenderingContext2D, soft: CanvasRenderingContext2D, ribbons: Ribbon[], w: number, h: number, t: number, fourLayer: boolean, dims: Map<string, number>) {
  ctx.clearRect(0, 0, w, h);
  ctx.globalCompositeOperation = 'lighter';
  ctx.lineCap = 'round';
  if (fourLayer) {
    for (const r of ribbons) {
      const alpha = r.alpha * (dims.get(r.group ?? '') ?? 1);
      trace(ctx, r, w, h, t);
      ctx.strokeStyle = r.color;
      ctx.globalAlpha = 0.05 * alpha;
      ctx.lineWidth = r.haze;
      ctx.stroke();
      ctx.globalAlpha = 0.07 * alpha;
      ctx.lineWidth = r.haze * 0.4;
      ctx.stroke();
      ctx.globalAlpha = 0.18 * alpha;
      ctx.lineWidth = r.width * 3.2;
      ctx.stroke();
      ctx.globalAlpha = alpha;
      ctx.lineWidth = r.width;
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = 'source-over';
    return;
  }
  soft.clearRect(0, 0, w, h);
  soft.globalCompositeOperation = 'lighter';
  // only the shadows belong here: the lines themselves run beside the canvas
  const aside = soft.canvas.width + 100;
  soft.shadowOffsetX = aside; // in canvas pixels, whatever the scale
  soft.save();
  soft.translate(-aside / SOFT, 0);
  for (const r of ribbons) {
    trace(soft, r, w, h, t);
    soft.strokeStyle = soft.shadowColor = r.color;
    soft.globalAlpha = r.alpha;
    soft.lineWidth = r.width;
    soft.shadowBlur = 7 * SOFT; // canvas pixels too
    soft.stroke();
  }
  soft.restore();
  ctx.globalAlpha = 1;
  ctx.drawImage(soft.canvas, 0, 0, w, h);
  for (const r of ribbons) {
    trace(ctx, r, w, h, t);
    ctx.strokeStyle = r.color;
    ctx.globalAlpha = 0.06 * r.alpha;
    ctx.lineWidth = r.haze;
    ctx.stroke();
    ctx.globalAlpha = r.alpha;
    ctx.lineWidth = r.width;
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = 'source-over';
}

/**
 * The feeling drawn as light: a night-blue sky with each feeling's ribbons moving very slowly over it.
 * Capped at 30 fps, stopped off screen, under another tab or page and in a background tab, one still frame under "reduce motion".
 */
export function MoodLight(props: MoodLightProps) {
  const { pick = null, fourLayer = false, transparent = false, noGrain = false, height, fadeTo, solid, animate = true, paused = false, radius = 0, style } = props;
  const C = useColors();
  const canvas = useRef<HTMLCanvasElement | null>(null);
  // tabs and pages under the open one stay mounted, and the browser still counts them as on screen
  const focused = useIsFocused();
  const rest = paused || !focused;
  const hold = useRef(rest);
  const wake = useRef<() => void>(() => {});
  useEffect(() => {
    hold.current = rest;
    if (!rest) wake.current();
  }, [rest]);
  const ribbons = useRibbons(props);
  // kept outside the drawing, so neither a pick nor a new size makes the light jump
  const clock = useRef(0);
  const dims = useRef(new Map<string, number>());
  const picked = useRef(pick);
  const settle = useRef<() => void>(() => {});
  useEffect(() => {
    picked.current = pick;
    settle.current();
  }, [pick]);

  useEffect(() => {
    const cv = canvas.current;
    const ctx = cv?.getContext('2d');
    const soft = document.createElement('canvas').getContext('2d');
    if (!cv || !ctx || !soft) return;
    const still = !animate || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    const shades = dims.current;
    let w = 0;
    let h = 0;
    let raf = 0;
    let seen = true;
    let last = -1000;
    const size = () => {
      const r = cv.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = r.width;
      h = r.height;
      cv.width = Math.round(w * dpr);
      cv.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      soft.canvas.width = Math.max(1, Math.round(w * SOFT));
      soft.canvas.height = Math.max(1, Math.round(h * SOFT));
      soft.setTransform(SOFT, 0, 0, SOFT, 0, 0);
      draw(ctx, soft, ribbons, w, h, clock.current, fourLayer, shades);
    };
    const loop = (now: number) => {
      raf = 0;
      if (!seen || document.hidden || hold.current) return;
      if (frameDue(last, now)) {
        clock.current += now - last > 200 ? 1000 / 30 : now - last;
        last = now;
        ease(shades, ribbons, picked.current, 0.25);
        draw(ctx, soft, ribbons, w, h, clock.current, fourLayer, shades);
      }
      raf = requestAnimationFrame(loop);
    };
    const start = () => {
      if (!still && seen && !document.hidden && !hold.current && !raf) raf = requestAnimationFrame(loop);
    };
    size();
    const ro = new ResizeObserver(size);
    ro.observe(cv);
    const io = new IntersectionObserver(([e]) => {
      seen = e.isIntersecting;
      start();
    });
    io.observe(cv);
    document.addEventListener('visibilitychange', start);
    wake.current = start;
    // a still light has no next frame to fade in
    settle.current = () => {
      if (!still) return;
      ease(shades, ribbons, picked.current, 1);
      draw(ctx, soft, ribbons, w, h, clock.current, fourLayer, shades);
    };
    start();
    return () => {
      wake.current = () => {};
      settle.current = () => {};
      cancelAnimationFrame(raf);
      ro.disconnect();
      io.disconnect();
      document.removeEventListener('visibilitychange', start);
    };
  }, [ribbons, animate, fourLayer]);

  const mask = fadeTo ? `linear-gradient(180deg, black ${(solid ?? 0.66) * 100}%, transparent)` : undefined;
  const sky = fadeTo
    ? `linear-gradient(180deg, ${C.nightTop}, ${C.nightLow} ${(solid ?? 0.78) * 100}%, ${fadeTo})`
    : `linear-gradient(180deg, ${C.nightTop}, ${C.nightLow})`;
  const g = noGrain ? null : grain();
  return (
    <View
      style={[{ height, borderRadius: radius, overflow: 'hidden' }, style]}
      pointerEvents="none"
      aria-hidden
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants">
      {!transparent && <div style={{ position: 'absolute', inset: 0, background: sky }} />}
      <canvas
        ref={canvas}
        style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', maskImage: mask, WebkitMaskImage: mask }}
      />
      {g && (
        <div
          style={{
            position: 'absolute',
            inset: 0,
            backgroundImage: `url(${g})`,
            backgroundSize: '160px',
            mixBlendMode: 'soft-light',
            opacity: 0.45,
            maskImage: mask,
            WebkitMaskImage: mask,
          }}
        />
      )}
    </View>
  );
}
