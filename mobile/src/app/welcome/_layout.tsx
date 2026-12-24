import { Stack } from 'expo-router';

import { useColors } from '@/lib/theme';

// Getting to know a new user, right after the account is made (profile.tasteDone === false, see (tabs)/_layout):
// clothing section (unless chosen before) -> cut -> what never to suggest -> ready.
// The style quiz is optional: it opens from the last page of the intro and from Settings > Style (`from`).
export default function WelcomeLayout() {
  const C = useColors();
  return (
    <Stack screenOptions={{ headerShown: false, animation: 'fade', contentStyle: { backgroundColor: C.bg } }}>
      <Stack.Screen name="index" />
      {/* sideways moves answer the cards there, so no swipe back (nor in the root layout) */}
      <Stack.Screen name="quiz" options={{ gestureEnabled: false }} />
      <Stack.Screen name="result" />
      <Stack.Screen name="cut" />
      <Stack.Screen name="avoid" />
      <Stack.Screen name="ready" />
    </Stack>
  );
}
