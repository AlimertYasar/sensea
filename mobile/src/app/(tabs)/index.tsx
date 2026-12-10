import Feather from '@expo/vector-icons/Feather';
import type React from 'react';
import { Image } from 'expo-image';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, TextInput, View } from 'react-native';
import Svg, { Defs, RadialGradient, Rect, Stop } from 'react-native-svg';

import { ConsentCard } from '@/components/ConsentCard';
import { DyeLoader } from '@/components/DyeLoader';
import { InstallHint } from '@/components/InstallHint';
import { HangerIcon } from '@/components/HangerIcon';
import { MoodSwatch } from '@/components/MoodSwatch';
import { PlannerSheet } from '@/components/PlannerSheet';
import { ModePicker, OccasionPicker, TodayStylePicker } from '@/components/OutfitOptions';
import { OutfitCard } from '@/components/OutfitCard';
import { Button, Chip, Screen, Txt } from '@/components/ui';
import { EMOTION_COLOR, EMOTIONS } from '@/lib/catalog';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { allOutfits } from '@/lib/journal';
import { track } from '@/lib/monitoring';
import { OCCASION_FOR, addDays, dateKey, planFor, planLine, planText, upcoming } from '@/lib/planner';
import { useStore } from '@/lib/store';
import { F, R, S, makeStyles, useColors } from '@/lib/theme';
import type { EmotionKey, Occasion, OutfitMode, Style, Weather } from '@/lib/types';
import { useChallenges } from '@/lib/useChallenges';
import { useGenerate } from '@/lib/useGenerate';
import { getWeather } from '@/lib/weather';

const MAX = 600;

export default function Home() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const name = useStore((s) => s.profile.name);
  const savedMode = useStore((s) => s.profile.outfitMode ?? 'drawing');
  const useWeather = useStore((s) => s.profile.useWeather);
  const outerwear = useStore((s) => s.profile.outerwear);
  const last = useStore((s) => s.entries[0]);
  const [text, setText] = useState('');
  const [occasion, setOccasion] = useState<Occasion>('everyday');
  const [todayStyle, setTodayStyle] = useState<Style | null>(null); // null = my saved style blend
  const myStyles = useStore((s) => s.profile.styles);
  const [weather, setWeather] = useState<Weather | null>(null);
  const { generate, loading, error, errorCode, setError } = useGenerate();
  const tier = useStore((s) => s.tier);
  const wardrobe = useStore((s) => s.wardrobe);
  const setProfile = useStore((s) => s.setProfile);
  // Premium Plus builds from the wardrobe right away; missing kinds are filled with suggestions
  const canUseWardrobe = tier === 'plus';
  // what this account may pick; a saved choice it can no longer use falls back to drawings
  const modeOk = (m: OutfitMode) => m === 'drawing' || m === 'real' || (m === 'wardrobe' && canUseWardrobe);
  const mode: OutfitMode = modeOk(savedMode) ? savedMode : 'drawing';
  const pickMode = (m: OutfitMode) => {
    if (modeOk(m)) return setProfile({ outfitMode: m });
    router.push('/paywall');
  };
  const { anchor, focus, ask, plan: planParam } = useLocalSearchParams<{ anchor?: string; focus?: string; ask?: string; plan?: string }>();
  const plans = useStore((s) => s.plans);
  const markPlanUsed = useStore((s) => s.markPlanUsed);
  const [planOpen, setPlanOpen] = useState(planParam === '1');
  const [now0] = useState(() => new Date());
  const todayKey = dateKey(now0);
  const todayPlan = planFor(plans, todayKey);
  const tomorrowPlan = planFor(plans, dateKey(addDays(now0, 1)));
  const nextPlan = upcoming(plans, now0).find((p) => p.date > todayKey);
  const setFeedback = useStore((s) => s.setFeedback);
  const setWorn = useStore((s) => s.setWorn);
  const markAsked = useStore((s) => s.markAsked);
  const [thanks, setThanks] = useState(false);
  const anchorItem = tier === 'plus' ? wardrobe.find((w) => w.id === anchor) : undefined;
  const clearAnchor = () => router.setParams({ anchor: undefined });

  useEffect(() => {
    // The chip is hidden while useWeather is off, so stale data never shows; just refresh when it's on.
    if (!useWeather) return;
    let live = true;
    getWeather(false).then((w) => live && setWeather(w));
    return () => {
      live = false;
    };
  }, [useWeather]);

  // Weather is the default; people who turned it off (or refused location) can turn it back on from here.
  const turnOnWeather = async () => {
    setError(null);
    const w = await getWeather(true);
    setProfile({ locationAsked: true });
    if (!w) return setError(t.weatherDenied);
    setWeather(w);
    setProfile({ useWeather: true });
  };

  const addFeeling = (k: EmotionKey) => {
    const word = t.emotionWord[k];
    setError(null);
    setText((prev) => {
      if (prev.toLocaleLowerCase(locale).includes(word)) return prev;
      const base = prev.trim();
      return (base ? `${base}${/[.!?…,]$/.test(base) ? ' ' : ', '}${word}` : word.charAt(0).toLocaleUpperCase(locale) + word.slice(1)).slice(0, MAX);
    });
  };

  // The plan's outfit is made only when they press the button (never on open or from a notification).
  const makePlanOutfit = async () => {
    if (!todayPlan) return;
    if (todayPlan.entryId && useStore.getState().entries.some((e) => e.id === todayPlan.entryId)) {
      return router.push({ pathname: '/result/[id]', params: { id: todayPlan.entryId } });
    }
    const text = planText(todayPlan, { activity: t.planActivity, moodWord: t.emotionWord, today: t.planText });
    const id = await generate(text, OCCASION_FOR[todayPlan.activity], null, undefined, mode);
    if (id) {
      markPlanUsed(todayPlan.date, id);
      router.push({ pathname: '/result/[id]', params: { id, ...(mode !== 'drawing' ? { auto: '1' } : {}) } });
    }
  };

  const submit = async () => {
    const id = await generate(text, occasion, todayStyle, anchorItem ? [anchorItem.id] : undefined, anchorItem ? 'wardrobe' : mode);
    if (id) {
      setText('');
      if (anchorItem) clearAnchor();
      router.push({ pathname: '/result/[id]', params: { id, ...(mode !== 'drawing' || anchorItem ? { auto: '1' } : {}) } });
    }
  };

  const today = new Date().toLocaleDateString(locale === 'tr' ? 'tr-TR' : 'en-GB', { weekday: 'long', day: 'numeric', month: 'long' });

  const initial = (name || 'S').trim().charAt(0).toLocaleUpperCase(locale);

  // Evening question: today's outfit, after 17:00 (or when opened from the evening reminder)
  const now = new Date();
  const isToday = !!last && new Date(last.createdAt).toDateString() === now.toDateString();
  const askEntry =
    isToday && last && !last.asked && last.worn == null && !last.feedback?.[last.favorite ?? 0] && (now.getHours() >= 17 || ask === '1')
      ? last
      : null;
  const answer = (v: 'good' | 'ok' | 'bad' | 'skip') => {
    if (!askEntry) return;
    const idx = askEntry.favorite ?? 0;
    if (v !== 'skip') setWorn(askEntry.id, idx);
    if (v === 'good') setFeedback(askEntry.id, idx, 'like');
    if (v === 'bad') setFeedback(askEntry.id, idx, 'dislike');
    markAsked(askEntry.id);
    if (v !== 'skip') {
      track(v === 'bad' ? 'outfit_dislike' : 'outfit_worn');
      setThanks(true);
    }
  };

  return (
    <Screen
      overlay={loading ? <DyeLoader /> : null}
      footer={<Button label={loading ? t.reading : t.create} onPress={submit} loading={loading} disabled={!text.trim()} />}>
      {/* a little warm light in the corner */}
      <View pointerEvents="none" style={styles.glow}>
        <Svg width="100%" height="100%">
          <Defs>
            <RadialGradient id="glow" cx="50%" cy="50%" r="50%">
              <Stop offset="0" stopColor={last ? EMOTION_COLOR[last.rec.dominant] : C.glow} stopOpacity={C.scheme === 'light' ? 0.42 : 0.3} />
              <Stop offset="1" stopColor={C.bg} stopOpacity={0} />
            </RadialGradient>
          </Defs>
          <Rect x="0" y="0" width="100%" height="100%" fill="url(#glow)" />
        </Svg>
      </View>

      <View style={styles.header}>
        <Pressable
          accessibilityRole="button"
          onPress={() => router.push('/journal')}
          hitSlop={8}
          style={({ pressed }) => [styles.headerLeft, pressed && { opacity: 0.6 }]}>
          <Feather name="calendar" size={20} color={C.text} />
          <Txt v="smallSemi">{t.tabJournal}</Txt>
        </Pressable>
        <Txt v="h3" style={styles.brand}>
          Sensea
        </Txt>
        <View style={styles.headerRight}>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t.tabWardrobe}
            onPress={() => router.push('/wardrobe')}
            hitSlop={8}
            style={({ pressed }) => [styles.headerIcon, pressed && { opacity: 0.6 }]}>
            <HangerIcon size={20} color={C.text} />
          </Pressable>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t.tabProfile}
            onPress={() => router.push('/profile')}
            hitSlop={8}
            style={({ pressed }) => [styles.avatar, pressed && { opacity: 0.7 }]}>
            <Txt v="bodySemi">{initial}</Txt>
          </Pressable>
        </View>
      </View>

      <ConsentCard />

      {/* asked once, on the first cool day: should cold-weather outfits get a coat or jacket? */}
      {useWeather && weather && weather.temp_c <= 15 && outerwear == null && (
        <View style={styles.ask} accessibilityLiveRegion="polite">
          <Txt v="bodySemi">{t.outerwearQ}</Txt>
          <Txt v="small" color={C.textDim}>
            {t.outerwearHint}
          </Txt>
          <View style={styles.askRow}>
            <Chip label={t.yes} onPress={() => setProfile({ outerwear: true })} />
            <Chip label={t.no} onPress={() => setProfile({ outerwear: false })} />
          </View>
        </View>
      )}

      {askEntry && (
        <View style={styles.ask}>
          <Txt v="bodySemi">{t.askTitle}</Txt>
          <Txt v="small" color={C.textDim} numberOfLines={2}>
            {askEntry.rec.outfits[askEntry.favorite ?? 0]?.title} · {t.askHint}
          </Txt>
          <View style={styles.askRow}>
            <Chip label={t.askGood} onPress={() => answer('good')} />
            <Chip label={t.askOk} onPress={() => answer('ok')} />
            <Chip label={t.askBad} onPress={() => answer('bad')} />
            <Chip label={t.askNotWorn} onPress={() => answer('skip')} />
          </View>
        </View>
      )}
      {thanks && !askEntry && (
        <Txt v="small" color={C.textDim} style={{ marginTop: S.md }} accessibilityLiveRegion="polite">
          {t.askThanks}
        </Txt>
      )}

      {todayPlan && (
        <View style={styles.ask}>
          <Txt v="bodySemi" accessibilityRole="header">
            {planLine(t.planToday, t.planActivity[todayPlan.activity], useWeather ? weather?.temp_c : null)}
          </Txt>
          {(todayPlan.mood || todayPlan.note) && (
            <Txt v="small" color={C.textDim} numberOfLines={2}>
              {[todayPlan.mood ? t.emotion[todayPlan.mood] : null, todayPlan.note].filter(Boolean).join(' · ')}
            </Txt>
          )}
          <Button
            label={todayPlan.entryId ? t.planSee : t.create}
            onPress={makePlanOutfit}
            loading={loading}
            kind={todayPlan.entryId ? 'ghost' : 'primary'}
            style={{ marginTop: S.md }}
          />
        </View>
      )}

      <Txt v="smallSemi" color={C.textDim} style={{ marginTop: S.xl }}>
        {name ? fmt(t.helloName, { name }) : t.hello} · {today}
      </Txt>
      <Txt v="display" style={styles.title} accessibilityRole="header">
        {t.homeTitle}
      </Txt>

      {anchorItem && (
        <View style={styles.anchor}>
          <Image
            source={{ uri: anchorItem.cutoutUri ?? anchorItem.photoUri }}
            style={styles.anchorPhoto}
            contentFit={anchorItem.cutoutUri ? 'contain' : 'cover'}
          />
          <View style={{ flex: 1 }}>
            <Txt v="tiny" color={C.textFaint}>
              {t.anchorText}
            </Txt>
            <Txt v="bodySemi" numberOfLines={1}>
              {anchorItem.name}
            </Txt>
          </View>
          <Pressable accessibilityRole="button" accessibilityLabel={t.cancel} onPress={clearAnchor} hitSlop={8} style={styles.anchorX}>
            <Feather name="x" size={18} color={C.textDim} />
          </Pressable>
        </View>
      )}

      <View style={styles.inputWrap}>
        <TextInput
          value={text}
          onChangeText={(v) => {
            setText(v.slice(0, MAX));
            if (error) setError(null);
          }}
          placeholder={t.placeholder}
          placeholderTextColor={C.textFaint}
          autoFocus={focus === '1'}
          multiline
          maxLength={MAX}
          style={styles.input}
          accessibilityLabel={t.homeTitle}
          textAlignVertical="top"
        />
        <Txt v="tiny" color={C.textFaint} style={styles.counter}>
          {text.length} / {MAX}
        </Txt>
      </View>

      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        style={styles.quick}
        contentContainerStyle={{ gap: 8, paddingHorizontal: S.gutter }}
        accessibilityLabel={t.quickFeelings}>
        {EMOTIONS.map((k) => (
          <Chip key={k} plus label={t.emotion[k]} onPress={() => addFeeling(k)} />
        ))}
      </ScrollView>

      {!useWeather && (
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={`${t.weatherOff}. ${t.weatherTurnOn}`}
          onPress={turnOnWeather}
          style={({ pressed }) => [styles.row, pressed && { opacity: 0.6 }]}>
          <Feather name="cloud-off" size={20} color={C.textFaint} />
          <Txt v="body" color={C.textDim} style={styles.grow}>
            {t.weatherOff}
          </Txt>
          <Txt v="smallSemi">{t.weatherTurnOn}</Txt>
        </Pressable>
      )}

      {useWeather && weather && (
        <View style={styles.row} accessibilityLabel={`${weather.temp_c}°, ${t.condition[weather.condition]}`}>
          <Feather
            name={weather.condition === 'rain' ? 'cloud-rain' : weather.condition === 'clear' ? 'sun' : weather.condition === 'snow' ? 'cloud-snow' : 'cloud'}
            size={20}
            color={weather.condition === 'clear' ? '#E8A33A' : C.textDim}
          />
          <Txt v="body">
            {weather.temp_c}°C · {t.condition[weather.condition]}
          </Txt>
        </View>
      )}

      <ModePicker
        value={mode}
        locks={{ real: tier === 'free' ? t.freeWeekly : undefined, wardrobe: tier !== 'plus' ? t.modeLockedPlus : undefined }}
        onPick={pickMode}
      />
      <OccasionPicker value={occasion} onPick={setOccasion} />
      <TodayStylePicker value={todayStyle} mine={myStyles} onPick={setTodayStyle} />


      {error && (
        <View style={styles.error} accessibilityLiveRegion="polite">
          <Feather name="alert-circle" size={16} color={C.danger} />
          <Txt v="small" color={C.danger} style={{ flex: 1 }}>
            {error}
          </Txt>
        </View>
      )}
      {errorCode === 'daily' && (
        <Button label={t.upgrade} kind="ghost" onPress={() => router.push('/paywall')} style={{ marginTop: S.md }} />
      )}

      {last && (
        <Pressable
          accessibilityRole="button"
          onPress={() => router.push({ pathname: '/result/[id]', params: { id: last.id } })}
          style={({ pressed }) => [styles.last, pressed && { opacity: 0.85 }]}>
          <MoodSwatch emotions={last.rec.emotions} height={52} radius={6} style={{ width: 52 }} />
          <View style={{ flex: 1 }}>
            <Txt v="tiny" color={C.textFaint}>
              {t.lastReading}
            </Txt>
            <Txt v="smallSemi" numberOfLines={1}>
              {t.emotion[last.rec.dominant]} · {last.rec.outfits[0]?.title}
            </Txt>
          </View>
          <Feather name="chevron-right" size={20} color={C.textFaint} />
        </Pressable>
      )}

      <Pressable
        accessibilityRole="button"
        onPress={() => setPlanOpen(true)}
        style={({ pressed }) => [styles.last, { marginTop: last ? S.sm : S.xl }, pressed && { opacity: 0.85 }]}>
        <View style={styles.planIcon}>
          <Feather name="sunrise" size={22} color={C.text} />
        </View>
        <View style={{ flex: 1 }}>
          <Txt v="tiny" color={C.textFaint}>
            {tomorrowPlan || nextPlan ? t.planEdit : t.planWhat}
          </Txt>
          <Txt v="smallSemi" numberOfLines={1}>
            {tomorrowPlan
              ? fmt(t.planUpcoming, { day: t.planTomorrowDay, activity: t.planActivity[tomorrowPlan.activity] })
              : t.planTomorrow}
          </Txt>
        </View>
        <Feather name="chevron-right" size={20} color={C.textFaint} />
      </Pressable>
      <PlannerSheet visible={planOpen} onClose={() => setPlanOpen(false)} />

      {last && <ChallengesRow />}

      {/* the latest outfits, a swipe away; hidden until there is one */}
      <RecentOutfits />

      {/* ask to install only once they've seen what Sensea does */}
      {last && <InstallHint />}
    </Screen>
  );
}

const RECENT_W = 124;

/** "Son kombinlerin": the last six outfits sideways, then "See all" (My outfits). */
function RecentOutfits() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const entries = useStore((s) => s.entries);
  const recent = useMemo(() => allOutfits(entries).slice(0, 6), [entries]);
  if (!recent.length) return null;
  return (
    <View style={{ marginTop: S.xl }}>
      <View style={styles.recentHead}>
        <Txt v="label" color={C.textDim} accessibilityRole="header">
          {t.recentOutfits.toLocaleUpperCase()}
        </Txt>
        <Pressable accessibilityRole="button" onPress={() => router.push('/saved')} hitSlop={8}>
          <Txt v="smallSemi" style={{ textDecorationLine: 'underline' }}>
            {t.seeAll}
          </Txt>
        </Pressable>
      </View>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.recentRail} contentContainerStyle={styles.recentIn}>
        {recent.map((r) => (
          <OutfitCard
            key={`${r.entry.id}:${r.index}`}
            item={r}
            width={RECENT_W}
            compact
            onPress={() => router.push({ pathname: '/result/[id]', params: { id: r.entry.id, o: String(r.index) } })}
          />
        ))}
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={t.seeAll}
          onPress={() => router.push('/saved')}
          style={({ pressed }) => [styles.recentAll, pressed && { opacity: 0.7 }]}>
          <Feather name="grid" size={20} color={C.text} />
          <Txt v="smallSemi">{t.seeAll}</Txt>
        </Pressable>
      </ScrollView>
    </View>
  );
}

/** "Haftanın görevleri · 1/3" with three small progress dots. */
function ChallengesRow() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const w = useChallenges();
  return (
    <Pressable
      accessibilityRole="button"
      onPress={() => router.push('/challenges')}
      style={({ pressed }) => [styles.last, { marginTop: S.sm }, pressed && { opacity: 0.85 }]}>
      <View style={styles.dots}>
        {w.list.map((c) => (
          <View key={c.key} style={[styles.dot, c.done && { backgroundColor: C.brand, borderColor: C.brand }]} />
        ))}
      </View>
      <View style={{ flex: 1 }}>
        <Txt v="tiny" color={C.textFaint}>
          {t.challengesRow} · {w.done}/3
        </Txt>
        <Txt v="smallSemi" numberOfLines={2}>
          {t.challenge[(w.list.find((c) => !c.done) ?? w.list[0]).key]}
        </Txt>
      </View>
      <Feather name="chevron-right" size={20} color={C.textFaint} />
    </Pressable>
  );
}

const useStyles = makeStyles((C) => StyleSheet.create({
  glow: { position: 'absolute', top: -140, right: -170, width: 420, height: 420 },
  recentHead: { flexDirection: 'row', alignItems: 'baseline', justifyContent: 'space-between', marginBottom: S.md },
  recentRail: { marginHorizontal: -S.gutter },
  recentIn: { gap: 12, paddingHorizontal: S.gutter },
  recentAll: {
    width: RECENT_W,
    height: Math.round(RECENT_W * 1.1),
    borderRadius: R.card,
    borderWidth: 1,
    borderColor: C.line,
    alignItems: 'center',
    justifyContent: 'center',
    gap: S.sm,
  },
  header: { flexDirection: 'row', alignItems: 'center', marginTop: S.sm, minHeight: 48 },
  headerLeft: { flexDirection: 'row', alignItems: 'center', gap: 8, flex: 1 },
  brand: { textAlign: 'center' },
  headerRight: { flex: 1, flexDirection: 'row', justifyContent: 'flex-end', alignItems: 'center', gap: 6 },
  headerIcon: { width: 40, height: 40, alignItems: 'center', justifyContent: 'center' },
  avatar: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: C.scheme === 'light' ? '#F1D9C9' : C.surfaceHigh,
  },
  title: { marginTop: S.sm, maxWidth: 520 },
  inputWrap: {
    marginTop: S.xl,
    backgroundColor: C.surface,
    borderRadius: R.input,
    borderWidth: 1,
    borderColor: C.line,
    minHeight: 170,
  },
  input: {
    flex: 1,
    minHeight: 150,
    padding: 18,
    paddingBottom: 32,
    color: C.text,
    fontFamily: F.body,
    fontSize: 17,
    lineHeight: 24,
  },
  anchor: {
    marginTop: S.xl,
    flexDirection: 'row',
    alignItems: 'center',
    gap: S.md,
    padding: 10,
    borderRadius: R.card,
    backgroundColor: C.surface,
    borderWidth: 1,
    borderColor: C.line,
  },
  anchorPhoto: { width: 52, height: 60, borderRadius: 8, backgroundColor: C.board },
  anchorX: { width: 36, height: 36, borderRadius: 18, alignItems: 'center', justifyContent: 'center' },
  counter: { position: 'absolute', right: 16, bottom: 12 },
  grow: { flex: 1 },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    minHeight: 54,
    borderTopWidth: 1,
    borderTopColor: C.line,
  },
  quick: { marginTop: S.md, marginBottom: S.md, marginHorizontal: -S.gutter },
  error: { flexDirection: 'row', gap: 8, alignItems: 'center', marginTop: S.lg },
  planIcon: { width: 52, height: 52, borderRadius: 6, alignItems: 'center', justifyContent: 'center', backgroundColor: C.surface },
  dots: { width: 52, height: 52, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 5 },
  dot: { width: 12, height: 12, borderRadius: 6, borderWidth: 1.5, borderColor: C.textFaint },
  ask: { marginTop: S.lg, padding: S.lg, borderRadius: R.card, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface, gap: 4 },
  askRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md },
  last: {
    marginTop: S.xl,
    flexDirection: 'row',
    alignItems: 'center',
    gap: S.md,
    padding: 10,
    borderRadius: R.card,
    borderWidth: 1,
    borderColor: C.line,
  },
}));
