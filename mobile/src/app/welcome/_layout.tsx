import { Stack } from 'expo-router';

import { useColors } from '@/lib/theme';

// Getting to know a new user. Right after the intro, before the account: clothing section -> age range -> style quiz
// (optional; not offered again when the last intro page already answered it, see goToQuizStep) -> cut (optional) -> name, weather and reminder (day). Once the account is made (profile.tasteDone ===
// false, see (tabs)/_layout): what never to suggest -> ready; whoever skipped the intro gets the first four there.
// The quiz also opens from Settings > Style (`from`).
export default function WelcomeLayout() {
  const C = useColors();
  return (
    <Stack screenOptions={{ headerShown: false, animation: 'fade', contentStyle: { backgroundColor: C.bg } }}>
      <Stack.Screen name="index" />
      <Stack.Screen name="age" />
      <Stack.Screen name="style" />
      {/* sideways moves answer the cards there, so no swipe back (nor in the root layout) */}
      <Stack.Screen name="quiz" options={{ gestureEnabled: false }} />
      <Stack.Screen name="result" />
      <Stack.Screen name="cut" />
      <Stack.Screen name="day" />
      <Stack.Screen name="avoid" />
      <Stack.Screen name="ready" />
    </Stack>
  );
}
