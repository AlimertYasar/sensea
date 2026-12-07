// per-weight imports so only the 7 weights we use end up in the build
import { BricolageGrotesque_500Medium } from "@expo-google-fonts/bricolage-grotesque/500Medium";
import { BricolageGrotesque_700Bold } from "@expo-google-fonts/bricolage-grotesque/700Bold";
import { BricolageGrotesque_800ExtraBold } from "@expo-google-fonts/bricolage-grotesque/800ExtraBold";
import { Figtree_400Regular } from "@expo-google-fonts/figtree/400Regular";
import { Figtree_500Medium } from "@expo-google-fonts/figtree/500Medium";
import { Figtree_600SemiBold } from "@expo-google-fonts/figtree/600SemiBold";
import { Figtree_700Bold } from "@expo-google-fonts/figtree/700Bold";
import { useFonts } from "expo-font";
import {
  DarkTheme,
  DefaultTheme,
  router,
  Stack,
  ThemeProvider,
} from "expo-router";
import * as SplashScreen from "expo-splash-screen";
import { StatusBar } from "expo-status-bar";
import { useEffect, useMemo, useState } from "react";

import { track, wrapRoot } from "@/lib/monitoring";
import { useLocale } from "@/lib/i18n";
import { listenForTaps, syncReminders } from "@/lib/notifications";
import { initPurchases, purchasesLogIn } from "@/lib/purchases";
import { WebFrame } from "@/components/WebFrame";
import { useStore } from "@/lib/store";
import { loadSession, useSession } from "@/lib/session";
import { startSync } from "@/lib/sync";
import { useColors } from "@/lib/theme";
import { warmUpApi } from "@/lib/web";

SplashScreen.preventAutoHideAsync().catch(() => {});
warmUpApi(); // website: wake a sleeping API while the page loads

function RootLayout() {
  const C = useColors();
  const [fontsLoaded, fontError] = useFonts({
    BricolageGrotesque_500Medium,
    BricolageGrotesque_700Bold,
    BricolageGrotesque_800ExtraBold,
    Figtree_400Regular,
    Figtree_500Medium,
    Figtree_600SemiBold,
    Figtree_700Bold,
  });
  const hydrated = useStore((s) => s.hydrated);
  const onboarded = useStore((s) => s.profile.onboarded);
  // Never wait forever: if fonts fail or are slow (mobile data, Safari), start with system fonts.
  const [fontTimeout, setFontTimeout] = useState(false);
  useEffect(() => {
    const id = setTimeout(() => setFontTimeout(true), 3500);
    return () => clearTimeout(id);
  }, []);
  const sessionReady = useSession((s) => s.ready);
  const signedIn = useSession((s) => !!s.token);
  useEffect(() => {
    loadSession();
  }, []);
  useEffect(() => {
    if (hydrated && sessionReady) startSync();
  }, [hydrated, sessionReady]);
  const ready = (fontsLoaded || !!fontError || fontTimeout) && hydrated && sessionReady;

  const installId = useStore((s) => s.installId);

  useEffect(() => {
    if (ready) SplashScreen.hideAsync().catch(() => {});
  }, [ready]);

  useEffect(() => {
    if (!hydrated) return;
    initPurchases(installId).then(() => {
      // purchases belong to the account (RevenueCat app user id = account id)
      const id = useSession.getState().account?.id;
      if (id) purchasesLogIn(id);
    });
    track("app_open");
  }, [hydrated, installId]);

  // Keep scheduled reminders in line with settings and language (also re-done after app updates).
  const locale = useLocale();
  const reminderOn = useStore((s) => s.profile.reminderOn);
  const reminderHour = useStore((s) => s.profile.reminderHour);
  const reminderMinute = useStore((s) => s.profile.reminderMinute);
  const weeklyOn = useStore((s) => s.profile.weeklyOn);
  useEffect(() => {
    if (!hydrated) return;
    syncReminders({
      reminderOn,
      reminderHour,
      reminderMinute,
      weeklyOn,
      locale,
    });
  }, [hydrated, reminderOn, reminderHour, reminderMinute, weeklyOn, locale]);

  useEffect(() => {
    if (!ready || !onboarded || !signedIn) return;
    return listenForTaps((url) => router.navigate(url as never));
  }, [ready, onboarded, signedIn]);

  // Website: the page behind the app (and the browser bars) follow the app's own theme, not the phone's.
  useEffect(() => {
    if (typeof document === "undefined") return;
    document.documentElement.style.backgroundColor = C.bg;
    document.body.style.backgroundColor = C.bg;
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content", C.bg);
  }, [C.bg]);

  const theme = useMemo(() => {
    const base = C.scheme === "light" ? DefaultTheme : DarkTheme;
    return {
      ...base,
      colors: {
        ...base.colors,
        background: C.bg,
        card: C.bg,
        primary: C.brandSoft,
        text: C.text,
        border: C.line,
      },
    };
  }, [C]);

  if (!ready) return null;

  return (
    <ThemeProvider value={theme}>
      <StatusBar style={C.scheme === "light" ? "dark" : "light"} />
      <WebFrame>
        <Stack
          screenOptions={{
            headerShown: false,
            contentStyle: { backgroundColor: C.bg },
          }}
        >
          {/* Signed in and set up: the app. Not signed in: the welcome steps, then sign-in.
              Signed in on a new device without a saved profile: the welcome steps. */}
          <Stack.Protected guard={signedIn && onboarded}>
            <Stack.Screen name="(tabs)" />
            <Stack.Screen name="privacy" options={{ presentation: "modal" }} />
            <Stack.Screen
              name="result/[id]"
              options={{ animation: "slide_from_bottom" }}
            />
            <Stack.Screen name="paywall" options={{ presentation: "modal" }} />
            <Stack.Screen
              name="wardrobe/add"
              options={{ presentation: "modal" }}
            />
          </Stack.Protected>
          <Stack.Protected guard={!onboarded}>
            <Stack.Screen name="onboarding" />
          </Stack.Protected>
          <Stack.Protected guard={!signedIn && onboarded}>
            <Stack.Screen name="auth" />
          </Stack.Protected>

        </Stack>
      </WebFrame>
    </ThemeProvider>
  );
}

export default wrapRoot(RootLayout);
