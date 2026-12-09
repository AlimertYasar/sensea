import { Stack } from 'expo-router';

import { useColors } from '@/lib/theme';

// No tab bar: "Bugün" is the home screen; Günlük opens from the top left, Gardırop and the
// profile from the top right. Each slides in over Bugün and goes back with a swipe.
export default function MainLayout() {
  const C = useColors();
  return (
    <Stack
      screenOptions={{
        headerShown: false,
        contentStyle: { backgroundColor: C.bg },
        animation: 'slide_from_right',
      }}>
      <Stack.Screen name="index" />
      <Stack.Screen name="journal" options={{ animation: 'slide_from_left' }} />
      <Stack.Screen name="wardrobe" />
      <Stack.Screen name="profile" />
      <Stack.Screen name="saved" />
    </Stack>
  );
}
