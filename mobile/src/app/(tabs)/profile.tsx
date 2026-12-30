import Feather from '@expo/vector-icons/Feather';
import Constants from 'expo-constants';
import { router } from 'expo-router';
import * as WebBrowser from 'expo-web-browser';
import { useMemo, useState } from 'react';
import { Alert, Linking, Platform, Pressable, StyleSheet, View } from 'react-native';

import { BrandBar } from '@/components/BrandBar';
import { Row, Section } from '@/components/settings';
import { VerifyEmail } from '@/components/VerifyEmail';
import { Screen, Segmented, Toggle, Txt } from '@/components/ui';
import { API_URL } from '@/lib/api';
import { EMOTION_COLOR } from '@/lib/catalog';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { manageUrl, purchasesAvailable } from '@/lib/purchases';
import { allOutfits, hasFeeling } from '@/lib/journal';
import { useSession } from '@/lib/session';
import { useDiscoverOpen } from '@/lib/serviceWatch';
import { useStore } from '@/lib/store';
import { F, R, S, makeStyles, readableOn, useColors, T } from '@/lib/theme';
import type { EmotionKey, Locale } from '@/lib/types';
import { useNow } from '@/lib/useNow';
import { askLocation } from '@/lib/weather';

const DAY = 86400000;

export default function Profile() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const profile = useStore((s) => s.profile);
  const setProfile = useStore((s) => s.setProfile);
  const clearHistory = useStore((s) => s.clearHistory);
  const entries = useStore((s) => s.entries);
  const outfitsN = useMemo(() => allOutfits(entries).length, [entries]);
  const discoverOpen = useDiscoverOpen();
  const tier = useStore((s) => s.tier);
  const account = useSession((s) => s.account);
  const [verifying, setVerifying] = useState(false);
  const [weatherNote, setWeatherNote] = useState(false);
  const [open, setOpen] = useState<null | 'language' | 'appearance'>(null);

  // Colour signature: one line per day for the last 30 days, in that day's main feeling.
  const now = useNow();
  const signature = useMemo(() => {
    const today = new Date(now);
    today.setHours(0, 0, 0, 0);
    const start = today.getTime() - 29 * DAY;
    const days: (EmotionKey | null)[] = Array(30).fill(null);
    const counts = new Map<EmotionKey, number>();
    let n = 0;
    for (const e of entries) {
      if (!hasFeeling(e) || e.createdAt < start) continue;
      n++;
      counts.set(e.rec.dominant, (counts.get(e.rec.dominant) ?? 0) + 1);
      const i = Math.floor((e.createdAt - start) / DAY);
      if (i >= 0 && i < 30 && !days[i]) days[i] = e.rec.dominant; // entries are newest first
    }
    const top = [...counts.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] ?? null;
    return { days, n, top };
  }, [entries, now]);

  const name = profile.name || account?.name || '';
  const initial = (name || account?.email || 'S').trim().charAt(0).toLocaleUpperCase(locale);
  const avatarColor = signature.top ? EMOTION_COLOR[signature.top] : C.surfaceHigh;

  const styleSummary = `${profile.styles.map((s) => t.style[s]).join(', ')}${profile.fit === 'unisex' ? '' : ` · ${t.fit[profile.fit]}`}`;
  const avoidN = profile.avoidColors.length + profile.avoidTypes.length;
  const avoidSummary = avoidN
    ? fmt(t.avoidCount, { c: profile.avoidColors.length, p: profile.avoidTypes.length })
    : t.avoidNone;
  const reminderSummary = profile.reminderOn
    ? `${String(profile.reminderHour).padStart(2, '0')}:${String(profile.reminderMinute).padStart(2, '0')}`
    : profile.weeklyOn
      ? t.reminderWeekly
      : t.remindersOff;
  const langLabel = profile.locale === 'tr' ? 'Türkçe' : profile.locale === 'en' ? 'English' : t.auto;
  const themeLabel = { dark: t.themeDark, light: t.themeLight, system: t.themeSystem }[profile.appearance];

  const toggleWeather = async (on: boolean) => {
    setWeatherNote(false);
    if (!on) return setProfile({ useWeather: false });
    const allowed = await askLocation();
    setProfile({ useWeather: allowed, locationAsked: true });
    if (!allowed) setWeatherNote(true);
  };

  const confirmClear = () => {
    if (Platform.OS === 'web') {
      if (globalThis.confirm?.(t.clearConfirm)) clearHistory();
      return;
    }
    Alert.alert(t.clearHistory, t.clearConfirm, [
      { text: t.cancel, style: 'cancel' },
      { text: t.delete, style: 'destructive', onPress: clearHistory },
    ]);
  };

  return (
    <Screen>
      <BrandBar />

      {/* Who you are */}
      <View style={styles.identity}>
        <View style={[styles.avatar, { backgroundColor: avatarColor }]}>
          <Txt style={[styles.avatarText, { color: signature.top ? readableOn(avatarColor) : C.text }]}>{initial}</Txt>
        </View>
        <View style={{ flex: 1, minWidth: 0 }}>
          <Txt v="h2" numberOfLines={1} accessibilityRole="header">
            {name || t.profileTitle}
          </Txt>
          {!!account?.email && (
            <Txt v="small" color={C.textDim} numberOfLines={1}>
              {account.email}
            </Txt>
          )}
        </View>
        <Pressable
          accessibilityRole="button"
          onPress={() => router.push('/paywall')}
          style={[styles.tier, tier !== 'free' && styles.tierOn]}>
          <Txt v="tiny" style={{ fontFamily: F.bodySemi }} color={tier !== 'free' ? C.onBrand : C.text}>
            {t.tierName[tier]}
          </Txt>
        </Pressable>
      </View>

      {/* Colour signature */}
      <Pressable accessibilityRole="button" onPress={() => router.push('/journal')} style={styles.signature}>
        <Txt v="smallSemi">{t.signatureTitle}</Txt>
        <View style={styles.strip}>
          {signature.days.map((k, i) => (
            <View key={i} style={[styles.bar, k ? { backgroundColor: EMOTION_COLOR[k] } : styles.barEmpty]} />
          ))}
        </View>
        <Txt v="small" color={C.textDim}>
          {signature.n && signature.top
            ? fmt(t.signatureLine, { emotion: t.emotion[signature.top].toLocaleLowerCase(locale), n: signature.n })
            : t.signatureEmpty}
        </Txt>
      </Pressable>

      <Section>
        <Row icon="grid" label={t.myOutfits} value={outfitsN ? String(outfitsN) : undefined} onPress={() => router.push('/saved')} />
        {discoverOpen && <Row icon="compass" label={t.myShares} onPress={() => router.push('/discover/mine')} />}
        <Row icon="gift" label={t.inviteRow} onPress={() => router.push('/settings/invite')} />
        {(account?.verify_email || verifying) && <Row icon="mail" label={t.verifyRow} onPress={() => setVerifying(true)} />}
      </Section>

      <Section title={t.secStyle}>
        <Row icon="feather" label={t.styleAndFit} value={styleSummary} onPress={() => router.push('/settings/style')} />
        <Row icon="slash" label={t.avoidRow} value={avoidSummary} onPress={() => router.push('/settings/avoid')} />
      </Section>

      <Section title={t.secPrefs}>
        <Row
          icon="cloud"
          label={t.useWeather}
          hint={weatherNote ? t.weatherDenied : t.weatherShort}
          right={<Toggle value={profile.useWeather} onChange={toggleWeather} label={t.useWeather} />}
        />
        {Platform.OS !== 'web' && (
          <Row icon="bell" label={t.remindersTitle} value={reminderSummary} onPress={() => router.push('/settings/reminders')} />
        )}
        <Row
          icon="globe"
          label={t.language}
          value={langLabel}
          chevron={false}
          right={<Feather name={open === 'language' ? 'chevron-up' : 'chevron-down'} size={18} color={C.textFaint} />}
          onPress={() => setOpen(open === 'language' ? null : 'language')}
        />
        {open === 'language' && (
          <View style={styles.inline}>
            <Segmented<'auto' | Locale>
              options={[
                { key: 'auto', label: t.auto },
                { key: 'tr', label: 'Türkçe' },
                { key: 'en', label: 'English' },
              ]}
              value={profile.locale ?? 'auto'}
              onChange={(k) => {
                setProfile({ locale: k === 'auto' ? null : k });
                setOpen(null);
              }}
            />
          </View>
        )}
        <Row
          icon="sun"
          label={t.appearance}
          value={themeLabel}
          chevron={false}
          right={<Feather name={open === 'appearance' ? 'chevron-up' : 'chevron-down'} size={18} color={C.textFaint} />}
          onPress={() => setOpen(open === 'appearance' ? null : 'appearance')}
        />
        {open === 'appearance' && (
          <View style={styles.inline}>
            <Segmented<'dark' | 'light' | 'system'>
              options={[
                { key: 'system', label: t.themeSystem },
                { key: 'light', label: t.themeLight },
                { key: 'dark', label: t.themeDark },
              ]}
              value={profile.appearance}
              onChange={(appearance) => {
                setProfile({ appearance });
                setOpen(null);
              }}
            />
          </View>
        )}
      </Section>

      <Section title={t.secAccount}>
        <Row icon="user" label={t.accountScreenTitle} value={account?.email ?? ''} onPress={() => router.push('/settings/account')} />
        <Row
          icon="star"
          label={t.subscription}
          value={t.tierName[tier]}
          onPress={() => (tier !== 'free' && purchasesAvailable && !account?.web_billing ? Linking.openURL(manageUrl!) : router.push('/paywall'))}
        />
      </Section>

      <Section title={t.secMore}>
        <Row icon="help-circle" label={t.helpRow} onPress={() => router.push('/settings/help')} />
        <Row icon="file-text" label={t.terms} onPress={() => WebBrowser.openBrowserAsync(`${API_URL}/terms`)} />
        <Row icon="shield" label={t.privacy} onPress={() => router.push('/privacy')} />
        <Row icon="trash-2" label={t.clearHistory} danger chevron={false} disabled={!entries.length} onPress={confirmClear} />
      </Section>

      <Txt v="tiny" color={C.textFaint} style={{ marginTop: S.xl, textAlign: 'center' }}>
        Sensea {t.version} {Constants.expoConfig?.version ?? ''}
      </Txt>
      {verifying && <VerifyEmail onClose={() => setVerifying(false)} />}
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    identity: { flexDirection: 'row', alignItems: 'center', gap: S.lg, marginTop: S.sm },
    avatar: { width: 64, height: 64, borderRadius: 32, alignItems: 'center', justifyContent: 'center' },
    avatarText: { ...T.h1 },
    tier: { minHeight: 36, justifyContent: 'center',
      paddingHorizontal: 12,
      paddingVertical: 6,
      borderRadius: R.chip,
      borderWidth: 1,
      borderColor: C.line,
    },
    tierOn: { backgroundColor: C.brand, borderColor: C.brand },
    signature: { marginTop: S.xl, gap: S.sm },
    strip: { flexDirection: 'row', gap: 2, height: 44 },
    bar: { flex: 1, borderRadius: 2 },
    barEmpty: { backgroundColor: C.surfaceHigh },
    inline: { paddingVertical: S.md, borderBottomWidth: 1, borderBottomColor: C.line },
  }),
);
