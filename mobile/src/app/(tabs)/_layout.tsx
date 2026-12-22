import { Tabs } from 'expo-router/js-tabs';

import { TabBar } from '@/components/TabBar';
import { useColors } from '@/lib/theme';

// The bottom menu. "index" (Bugün, the logo) comes first so the Android back button returns to it; TabBar puts it in
// the middle. Everything else (result, settings, report...) opens above the menu, from the root stack.
export default function MainLayout() {
  const C = useColors();
  return (
    <Tabs tabBar={(p) => <TabBar {...p} />} screenOptions={{ headerShown: false, sceneStyle: { backgroundColor: C.bg } }}>
      <Tabs.Screen name="index" />
      <Tabs.Screen name="journal" />
      <Tabs.Screen name="saved" />
      <Tabs.Screen name="wardrobe" />
      <Tabs.Screen name="profile" />
    </Tabs>
  );
}
