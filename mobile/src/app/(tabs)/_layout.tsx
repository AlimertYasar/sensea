import { Redirect } from 'expo-router';
import { Tabs } from 'expo-router/js-tabs';
import { ActivityIndicator, View } from 'react-native';

import { TabBar } from '@/components/TabBar';
import { useSession } from '@/lib/session';
import { useKeepChallenges } from '@/lib/useChallenges';
import { useStore } from '@/lib/store';
import { useColors } from '@/lib/theme';

// The bottom menu. "index" (Bugün, the logo) comes first so the Android back button returns to it; TabBar puts it in
// the middle. Everything else (result, settings, report...) opens above the menu, from the root stack.
export default function MainLayout() {
  const C = useColors();
  const isNew = useStore((s) => s.profile.tasteDone === false);
  const arriving = useSession((s) => s.arriving);
  if (arriving)
    return (
      <View style={{ flex: 1, justifyContent: 'center', backgroundColor: C.bg }}>
        <ActivityIndicator color={C.muted} />
      </View>
    );
  if (isNew) return <Redirect href="/welcome" />; // a new account gets to know us first
  return (
    <>
      <KeepChallenges />
      <Tabs tabBar={(p) => <TabBar {...p} />} screenOptions={{ headerShown: false, sceneStyle: { backgroundColor: C.bg } }}>
        <Tabs.Screen name="index" />
        <Tabs.Screen name="journal" />
        <Tabs.Screen name="saved" />
        <Tabs.Screen name="wardrobe" />
        <Tabs.Screen name="profile" />
        {/* no word of its own in the menu: opened from the compass at the top of every tab */}
        <Tabs.Screen name="discover" />
      </Tabs>
    </>
  );
}

/** On its own, so a new entry doesn't draw the menu again. */
function KeepChallenges() {
  useKeepChallenges();
  return null;
}
