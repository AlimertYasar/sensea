import { useEffect } from 'react';

import { LAUNCH_FADE_MS, LAUNCH_MIN_MS, endNight } from '@/lib/launch';

/**
 * Website: the breathing logo is plain HTML in public/index.html (#boot), so it shows while the app itself is still
 * downloading. Here it only fades away once the app is `ready`.
 */
export function LaunchScreen({ ready }: { ready: boolean }) {
  useEffect(() => {
    const boot = document.getElementById('boot');
    if (!ready) return;
    if (!boot) return endNight();
    const wait = Math.max(0, LAUNCH_MIN_MS - performance.now());
    const fade = setTimeout(() => {
      endNight();
      boot.style.opacity = '0';
      boot.style.pointerEvents = 'none';
    }, wait);
    const end = setTimeout(() => boot.remove(), wait + LAUNCH_FADE_MS + 50);
    return () => {
      clearTimeout(fade);
      clearTimeout(end);
    };
  }, [ready]);
  return null;
}
