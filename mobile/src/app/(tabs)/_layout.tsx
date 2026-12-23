import { Tabs } from 'expo-router/js-tabs';
import { useEffect } from 'react';

import { PageLoader } from '@/components/PageLoader';
import { TabBar } from '@/components/TabBar';
import { setTabsOpen } from '@/lib/launch';
import { useColors } from '@/lib/theme';

// The bottom menu. "index" (Bugün, the logo) comes first so the Android back button returns to it; TabBar puts it in
// the middle. Everything else (result, settings, report...) opens above the menu, from the root stack.
export default function MainLayout() {
  const C = useColors();
  useEffect(() => {
    setTabsOpen(true);
    return () => setTabsOpen(false);
  }, []);
  return (
    <Tabs
      tabBar={(p) => <TabBar {...p} />}
      // while the app opens, the page is empty with a breathing logo; the menu below already works
      screenLayout={({ children }) => (
        <>
          {children}
          <PageLoader />
        </>
      )}
      screenOptions={{ headerShown: false, sceneStyle: { backgroundColor: C.bg } }}>
      <Tabs.Screen name="index" />
      <Tabs.Screen name="journal" />
      <Tabs.Screen name="saved" />
      <Tabs.Screen name="wardrobe" />
      <Tabs.Screen name="profile" />
    </Tabs>
  );
}
