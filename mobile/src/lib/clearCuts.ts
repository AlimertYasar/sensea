import { useEffect } from 'react';

import { cleansPhotos, useCleansPhotos } from './access';
import { ApiError, clearShot } from './api';
import { aiNow } from './askAi';
import { deleteLocal, resizeToPng, savePng } from './media';
import { useStore } from './store';
import { unclear } from './unclear';

// Product shots of white pieces used to keep their white backdrop, which shows as a square on the outfit tray. Saved
// ones are sent once, one by one in the background, and come back transparent. The server says for free when a picture
// is transparent already.

let running = false;
const asked = new Set<string>(); // once per app start, also when it failed

async function run() {
  if (running || aiNow() !== 'on') return; // pictures go out only with permission
  running = true;
  try {
    for (;;) {
      const state = useStore.getState();
      const { wardrobe, installId } = state;
      const w = cleansPhotos(state) ? unclear(wardrobe).find((x) => !asked.has(x.id + x.cutoutUri)) : undefined;
      if (!w) return;
      const shot = w.cutoutUri!;
      asked.add(w.id + shot);
      const res = await resizeToPng(shot, 640)
        .then((png) => clearShot(png, w.color_hex, w.slot, installId))
        .catch((e) => {
          if (e instanceof ApiError && e.code !== 'invalid') throw e; // offline or over a limit: not this picture's fault
          return null; // unreadable picture: it must not hold up the others
        });
      const now = useStore.getState().wardrobe.find((x) => x.id === w.id);
      if (now?.cutoutUri !== shot) continue; // changed or deleted meanwhile
      const update = useStore.getState().updateWardrobeItem;
      if (res?.cutout) {
        update(w.id, { cutoutUri: savePng('wardrobe', `${w.id}-${Date.now().toString(36)}`, res.cutout), clear: true });
        deleteLocal(shot);
      } else update(w.id, res?.already_clear ? { clear: true } : { clearTries: (now.clearTries ?? 0) + 1 });
    }
  } catch {
    // the next start tries again
  } finally {
    running = false;
  }
}

/** For the screens that show wardrobe pieces on a tray. */
export function useClearCuts() {
  const cleans = useCleansPhotos();
  const waiting = useStore((s) => unclear(s.wardrobe).length);
  useEffect(() => {
    if (cleans && waiting) void run();
  }, [cleans, waiting]);
}
