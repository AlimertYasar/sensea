import { router } from 'expo-router';

/** Opens one of the bottom-menu screens from a page above it: closes that page first instead of stacking a second menu. */
export function openTab(url: string) {
  if (router.canDismiss()) router.dismissAll();
  router.navigate(url as never);
}

/** Closes the page. Opened by a link or reloaded (website), it has nothing under it: `home` opens instead. */
export function goBack(home = '/') {
  if (router.canGoBack()) router.back();
  else router.replace(home as never);
}
