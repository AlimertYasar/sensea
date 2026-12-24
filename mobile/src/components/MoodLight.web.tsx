import { useEffect, useMemo, useRef } from 'react';
import { View } from 'react-native';

import { buildRibbons, frameDue, ribbonY, type Ribbon } from '@/lib/moodLight';
import { useColors } from '@/lib/theme';
import { moodColors, type MoodLightProps } from './MoodLight.shared';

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

function draw(ctx: CanvasRenderingContext2D, ribbons: Ribbon[], w: number, h: number, t: number) {
  ctx.clearRect(0, 0, w, h);
  ctx.globalCompositeOperation = 'lighter';
  for (const r of ribbons) {
    ctx.beginPath();
    for (let x = -20; x <= w + 20; x += 8) {
      const y = ribbonY(r, x / w, t) * h;
      if (x === -20) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = r.color;
    ctx.globalAlpha = 0.06 * r.alpha;
    ctx.lineWidth = r.haze;
    ctx.stroke();
    ctx.globalAlpha = r.alpha;
    ctx.lineWidth = r.width;
    ctx.shadowColor = r.color;
    ctx.shadowBlur = 14;
    ctx.stroke();
    ctx.shadowBlur = 0;
  }
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = 'source-over';
}

/**
 * The feeling drawn as light: a night-blue sky with each feeling's ribbons moving very slowly over it.
 * Capped at 30 fps, paused off screen and in a background tab, one still frame under "reduce motion".
 */
export function MoodLight({ moods, seed, horizon = 0.62, height, fadeTo, solid, animate = true, paused = false, radius = 0, style }: MoodLightProps) {
  const C = useColors();
  const canvas = useRef<HTMLCanvasElement | null>(null);
  const hold = useRef(false);
  useEffect(() => {
    hold.current = paused;
  }, [paused]);
  const ribbons = useMemo(() => buildRibbons(moodColors(moods), seed, horizon), [moods, seed, horizon]);

  useEffect(() => {
    const cv = canvas.current;
    const ctx = cv?.getContext('2d');
    if (!cv || !ctx) return;
    const still = !animate || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    let w = 0;
    let h = 0;
    let raf = 0;
    let seen = true;
    let last = -1000;
    let t = 0;
    const size = () => {
      const r = cv.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = r.width;
      h = r.height;
      cv.width = Math.round(w * dpr);
      cv.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      draw(ctx, ribbons, w, h, t);
    };
    const loop = (now: number) => {
      raf = 0;
      if (!seen || document.hidden) return;
      if (!hold.current && frameDue(last, now)) {
        t += now - last > 200 ? 1000 / 30 : now - last;
        last = now;
        draw(ctx, ribbons, w, h, t);
      }
      raf = requestAnimationFrame(loop);
    };
    const start = () => {
      if (!still && seen && !document.hidden && !raf) raf = requestAnimationFrame(loop);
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
    start();
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      io.disconnect();
      document.removeEventListener('visibilitychange', start);
    };
  }, [ribbons, animate]);

  const mask = fadeTo ? `linear-gradient(180deg, black ${(solid ?? 0.66) * 100}%, transparent)` : undefined;
  const sky = fadeTo
    ? `linear-gradient(180deg, ${C.nightTop}, ${C.nightLow} ${(solid ?? 0.78) * 100}%, ${fadeTo})`
    : `linear-gradient(180deg, ${C.nightTop}, ${C.nightLow})`;
  const g = grain();
  return (
    <View
      style={[{ height, borderRadius: radius, overflow: 'hidden' }, style]}
      pointerEvents="none"
      aria-hidden
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants">
      <div style={{ position: 'absolute', inset: 0, background: sky }} />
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
