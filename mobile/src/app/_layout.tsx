// per-weight imports so only the weights we use end up in the build
import { Figtree_400Regular } from "@expo-google-fonts/figtree/400Regular";
import { Figtree_500Medium } from "@expo-google-fonts/figtree/500Medium";
import { Figtree_600SemiBold } from "@expo-google-fonts/figtree/600SemiBold";
import { InstrumentSans_400Regular } from "@expo-google-fonts/instrument-sans/400Regular";
import { InstrumentSans_500Medium } from "@expo-google-fonts/instrument-sans/500Medium";
import { NunitoSans_800ExtraBold } from "@expo-google-fonts/nunito-sans/800ExtraBold";
import { useFonts } from "expo-font";
import {
  DarkTheme,
  DefaultTheme,
  Stack,
  ThemeProvider,
} from "expo-router";
import * as SplashScreen from "expo-splash-screen";
import { StatusBar } from "expo-status-bar";
import { useEffect, useMemo, useState } from "react";

import { track, wrapRoot } from "@/lib/monitoring";
import { fmt, useLocale, useT } from "@/lib/i18n";
import { morningTime, planLine, upcoming } from "@/lib/planner";
import { getForecast } from "@/lib/weather";
import { listenForTaps, syncReminders } from "@/lib/notifications";
import { initPurchases } from "@/lib/purchases";
import { InviteLink } from "@/components/InviteLink";
import { LaunchScreen } from "@/components/LaunchScreen";
import { ServiceScreen } from "@/components/ServiceScreen";
import { WebFrame } from "@/components/WebFrame";
import { sweepPictures } from "@/lib/media";
import { openTab } from "@/lib/openTab";
import { useStore } from "@/lib/store";
import { captureInvite, loadSession, useSession } from "@/lib/session";
import { watchService } from "@/lib/serviceWatch";
import { startSync } from "@/lib/sync";
import { refreshAccount } from "@/lib/account";
import { collectPoints } from "@/lib/pointsStore";
import { useColors } from "@/lib/theme";
import { spacePresses, warmUpApi } from "@/lib/web";

SplashScreen.preventAutoHideAsync().catch(() => {});
warmUpApi(); // website: wake a sleeping API while the page loads
spacePresses();

// Pages opened from the main tabs: they slide in above the bottom menu.
const PAGES = [
  "report",
  "challenges",
  "capsule",
  "discover/[id]",
  "discover/mine",
  "settings/style",
  "settings/avoid",
  "settings/reminders",
  "settings/account",
  "settings/invite",
  "settings/points",
  "settings/help",
];

function RootLayout() {
  const C = useColors();
  const [fontsLoaded, fontError] = useFonts({
    InstrumentSans_400Regular,
    InstrumentSans_500Medium,
    Figtree_400Regular,
    Figtree_500Medium,
    Figtree_600SemiBold,
    NunitoSans_800ExtraBold,
  });
  // website: the keyboard focus ring and fields the browser filled in follow the app's theme (see public/index.html)
  useEffect(() => {
    if (typeof document === "undefined") return;
    const root = document.documentElement.style;
    root.setProperty("--sensea-accent", C.accent);
    root.setProperty("--sensea-ink", C.text);
    root.setProperty("--sensea-field", C.surface);
  }, [C.accent, C.text, C.surface]);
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
  const invited = useSession((s) => s.invited);
  useEffect(() => {
    loadSession();
    captureInvite();
    watchService(); // maintenance, or a server that doesn't answer
  }, []);
  useEffect(() => {
    if (!hydrated || !sessionReady) return;
    sweepPictures(useStore.getState()); // before anything new is saved
    startSync();
  }, [hydrated, sessionReady]);
  useEffect(() => {
    if (!hydrated || !signedIn) return;
    refreshAccount(); // picks up a tier granted to the account
    collectPoints().catch(() => {}); // points paid for just before the app was closed
  }, [hydrated, signedIn]);
  const ready = (fontsLoaded || !!fontError || fontTimeout) && hydrated && sessionReady;

  const installId = useStore((s) => s.installId);

  useEffect(() => {
    if (hydrated && sessionReady) void initPurchases(installId); // later sign-ins: lib/account.ts
  }, [hydrated, sessionReady, installId]);
  useEffect(() => {
    if (hydrated) track("app_open");
  }, [hydrated]);

  // Keep scheduled reminders in line with settings and language (also re-done after app updates).
  const locale = useLocale();
  useEffect(() => {
    // website: screen readers and the browser's translator go by this
    if (typeof document !== "undefined") document.documentElement.lang = locale;
  }, [locale]);
  const reminderOn = useStore((s) => s.profile.reminderOn);
  const reminderHour = useStore((s) => s.profile.reminderHour);
  const reminderMinute = useStore((s) => s.profile.reminderMinute);
  const weeklyOn = useStore((s) => s.profile.weeklyOn);
  const eveningOn = useStore((s) => s.profile.eveningOn ?? false);
  const plannerOn = useStore((s) => s.profile.plannerOn ?? false);
  const plannerHour = useStore((s) => s.profile.plannerHour ?? 21);
  const plannerMinute = useStore((s) => s.profile.plannerMinute ?? 0);
  const leadStyle = useStore((s) => s.profile.style);
  const plans = useStore((s) => s.plans);
  const t = useT();
  useEffect(() => {
    if (!hydrated) return;
    let live = true;
    (async () => {
      // planned days get a morning reminder with that day's forecast (it never makes an outfit by itself)
      const now = new Date();
      const coming = plannerOn ? upcoming(plans, now) : [];
      const forecast = coming.length ? await getForecast() : {};
      const planMornings = coming.flatMap((p) => {
        const at = morningTime(p, reminderHour, reminderMinute, now);
        return at
          ? [{ at, title: planLine(t.planToday, t.planActivity[p.activity], forecast[p.date]?.temp_c), body: fmt(t.planMorningBody, { style: t.style[leadStyle] }) }]
          : [];
      });
      if (!live) return;
      await syncReminders({
        reminderOn,
        reminderHour,
        reminderMinute,
        weeklyOn,
        eveningOn,
        locale,
        planner: { on: plannerOn, hour: plannerHour, minute: plannerMinute, title: t.planWhat, body: t.planEveningBody },
        planMornings,
      });
    })();
    return () => {
      live = false;
    };
  }, [hydrated, reminderOn, reminderHour, reminderMinute, weeklyOn, eveningOn, locale, plannerOn, plannerHour, plannerMinute, plans, leadStyle, t]);

  useEffect(() => {
    if (!ready || !onboarded || !signedIn) return;
    return listenForTaps(openTab);
  }, [ready, onboarded, signedIn]);

  // Website: the page behind the app (and the browser bars) follow the app's own theme, not the phone's.
  useEffect(() => {
    if (typeof document === "undefined") return;
    document.documentElement.style.backgroundColor = C.bg;
    document.body.style.backgroundColor = C.bg;
    document.querySelectorAll('meta[name="theme-color"]').forEach((m) => m.setAttribute("content", C.bg));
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

  const app = ready && (
    <ThemeProvider value={theme}>
      <StatusBar style={C.scheme === "light" ? "dark" : "light"} />
      <WebFrame>
        {invited && !signedIn ? <InviteLink /> : <Stack
          screenOptions={{
            headerShown: false,
            contentStyle: { backgroundColor: C.bg },
          }}
        >
          {/* Signed in and set up: the app. Not signed in: the welcome steps, then sign-in.
              Signed in on a new device without a saved profile: the welcome steps. */}
          <Stack.Protected guard={signedIn && onboarded}>
            <Stack.Screen name="(tabs)" />
            {PAGES.map((name) => (
              <Stack.Screen key={name} name={name} options={{ animation: "slide_from_right" }} />
            ))}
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
            <Stack.Screen name="wardrobe/try" options={{ animation: "slide_from_bottom" }} />
          </Stack.Protected>
          <Stack.Protected guard={!onboarded}>
            <Stack.Screen name="onboarding" />
          </Stack.Protected>
          {/* new accounts start here (see (tabs)/_layout); the style quiz also opens from the intro and the settings */}
          <Stack.Protected guard={signedIn || !onboarded}>
            {/* no swipe back: sideways moves answer the quiz's cards, and the quiz is the first page of the welcome
                stack, so the swipe would close all of it. Its own pages still swipe back to each other. */}
            <Stack.Screen name="welcome" options={{ animation: "fade", gestureEnabled: false }} />
          </Stack.Protected>
          {/* Not signed in: one guest outfit first (trial redirects to auth once used or skipped) */}
          <Stack.Protected guard={!signedIn && onboarded}>
            <Stack.Screen name="trial" />
            <Stack.Screen name="auth" />
          </Stack.Protected>
          {/* asked before anything goes to AI, as a guest too */}
          <Stack.Screen
            name="permission"
            options={{ presentation: "transparentModal", animation: "fade", contentStyle: { backgroundColor: "transparent" } }}
          />
          {/* asked before a point is spent */}
          <Stack.Protected guard={signedIn && onboarded}>
            <Stack.Screen
              name="spend"
              options={{ presentation: "transparentModal", animation: "fade", contentStyle: { backgroundColor: "transparent" } }}
            />
          </Stack.Protected>

        </Stack>}
      </WebFrame>
    </ThemeProvider>
  );

  return (
    <>
      {app}
      {ready && <ServiceScreen />}
      <LaunchScreen ready={ready} />
    </>
  );
}

export default wrapRoot(RootLayout);
