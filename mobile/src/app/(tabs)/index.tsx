import Feather from '@expo/vector-icons/Feather';
import type React from 'react';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import { router, useLocalSearchParams, useNavigation } from 'expo-router';
import { useEffect, useMemo, useRef, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, TextInput, useWindowDimensions, View, type TextInputInstance } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { BrandBar } from '@/components/BrandBar';
import { ClosetWarning } from '@/components/ClosetWarning';
import { DyeLoader } from '@/components/DyeLoader';
import { InstallHint } from '@/components/InstallHint';
import { MoodLight } from '@/components/MoodLight';
import { PlannerSheet } from '@/components/PlannerSheet';
import { ModePicker, OccasionPicker, OptionRow, SeasonPicker, styleName, TodayStylePicker } from '@/components/OutfitOptions';
import { OutfitCard } from '@/components/OutfitCard';
import { Button, Chip, Panel, Screen, Sheet, Toggle, Txt, useLargeText } from '@/components/ui';
import { WeatherCredit } from '@/components/WeatherCredit';
import { usePaysByPoint, useWardrobeOpen } from '@/lib/access';
import { mayMake } from '@/lib/askAi';
import { EMOTION_COLOR, EMOTIONS } from '@/lib/catalog';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { allOutfits, hasFeeling, isMade, outfitHref } from '@/lib/journal';
import { CALM_MOODS, moodsOf, seedOf } from '@/lib/moodLight';
import { track } from '@/lib/monitoring';
import { OCCASION_FOR, addDays, dateKey, planFor, planLine, planText, upcoming } from '@/lib/planner';
import { useStore } from '@/lib/store';
import { R, S, T, makeStyles, useColors, withAlpha } from '@/lib/theme';
import type { EmotionKey, Occasion, OutfitMode, Season, Style, Weather } from '@/lib/types';
import { ChallengeCheer } from '@/components/ChallengeCheer';
import { useChallenges } from '@/lib/useChallenges';
import { useGenerate } from '@/lib/useGenerate';
import { useNow } from '@/lib/useNow';
import { autoSeason } from '@/lib/season';
import { useDiscoverOpen } from '@/lib/serviceWatch';
import { getWeather, startWeather } from '@/lib/weather';

const MAX = 600;
/** Own pieces only, and also when they don't suit the day (useGenerate). */
type Own = { only?: boolean; anyway?: boolean };

export default function Home() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const savedMode = useStore((s) => s.profile.outfitMode ?? 'drawing');
  const discoverOpen = useDiscoverOpen();
  const useWeather = useStore((s) => s.profile.useWeather);
  const outerwear = useStore((s) => s.profile.outerwear);
  const last = useStore((s) => s.entries.find(hasFeeling)); // try-ons, Discover outfits and those made without a word have none
  const lastMade = useStore((s) => s.entries.find(isMade));
  const ownOnly = useStore((s) => s.profile.ownOnly);
  const [text, setText] = useState('');
  const [opened, setSheet] = useState<'occasion' | 'style' | 'season' | null>(null);
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const [occasion, setOccasion] = useState<Occasion>('everyday');
  const [todayStyle, setTodayStyle] = useState<Style | null>(null); // null = my saved style blend
  const myStyles = useStore((s) => s.profile.styles);
  const [weather, setWeather] = useState<Weather | null>(null);
  const [pickedSeason, setPickedSeason] = useState<Season | null>(null); // null = the one that suits today
  const { generate, loading, error, errorCode, setError, warning, setWarning } = useGenerate();
  const [making, setMaking] = useState<'plan' | 'plain' | null>(null); // what the outfit being made comes from, when not from the text field
  // no bottom menu behind the "reading your mood" screen
  const navigation = useNavigation();
  useEffect(() => {
    navigation.setOptions({ tabBarStyle: loading ? { display: 'none' } : undefined });
  }, [navigation, loading]);
  const tier = useStore((s) => s.tier);
  const wardrobe = useStore((s) => s.wardrobe);
  const setProfile = useStore((s) => s.setProfile);
  // the wardrobe builds an outfit right away; missing kinds are filled with suggestions
  const canUseWardrobe = useWardrobeOpen();
  const byPoint = usePaysByPoint();
  // what this account may pick; a saved choice it can no longer use falls back to drawings
  const modeOk = (m: OutfitMode) => m === 'drawing' || m === 'real' || (m === 'wardrobe' && canUseWardrobe);
  const mode: OutfitMode = modeOk(savedMode) ? savedMode : 'drawing';
  const pickMode = (m: OutfitMode) => {
    if (modeOk(m)) return setProfile({ outfitMode: m });
    router.push('/paywall');
  };
  const { anchor, focus, ask, plan: planParam, pick, look } = useLocalSearchParams<{
    anchor?: string; focus?: string; ask?: string; plan?: string; pick?: string; look?: string;
  }>();
  // "?pick=season" opens that choice, "?look=wardrobe" switches to it (the week's challenges lead here)
  const sheet = opened ?? (pick === 'season' || pick === 'occasion' ? pick : null);
  const closeSheet = () => {
    setSheet(null);
    if (pick) router.setParams({ pick: undefined });
  };
  useEffect(() => {
    if (look !== 'wardrobe') return;
    if (canUseWardrobe) setProfile({ outfitMode: 'wardrobe' });
    router.setParams({ look: undefined });
  }, [look, canUseWardrobe, setProfile]);
  const plans = useStore((s) => s.plans);
  const markPlanUsed = useStore((s) => s.markPlanUsed);
  const [planOpen, setPlanOpen] = useState(false);
  // Bugün stays open under the bottom menu, so a reminder's "?plan=1" / "?focus=1" can arrive at any time
  const planShown = planOpen || planParam === '1';
  const closePlan = () => {
    setPlanOpen(false);
    if (planParam) router.setParams({ plan: undefined });
  };
  const input = useRef<TextInputInstance>(null);
  useEffect(() => {
    if (focus !== '1') return;
    input.current?.focus();
    router.setParams({ focus: undefined });
  }, [focus]);
  const now = useNow();
  const todayKey = dateKey(now);
  const todayPlan = planFor(plans, todayKey);
  const planOutfit = useStore((s) => (todayPlan?.entryId ? s.entries.find((e) => e.id === todayPlan.entryId)?.id : undefined)); // may have been deleted
  const tomorrowPlan = planFor(plans, dateKey(addDays(now, 1)));
  const nextPlan = upcoming(plans, now).find((p) => p.date > todayKey);
  const setFeedback = useStore((s) => s.setFeedback);
  const setWorn = useStore((s) => s.setWorn);
  const markAsked = useStore((s) => s.markAsked);
  const [thanks, setThanks] = useState(false);
  const anchorItem = canUseWardrobe ? wardrobe.find((w) => w.id === anchor) : undefined;
  const clearAnchor = () => router.setParams({ anchor: undefined });

  useEffect(() => {
    // The chip is hidden while useWeather is off, so stale data never shows; just refresh when it's on.
    if (!useWeather) return;
    let live = true;
    getWeather(false).then((w) => live && w && setWeather(w));
    return () => {
      live = false;
    };
  }, [useWeather, now]);

  // Weather is the default; people who turned it off (or refused location) can turn it back on from here.
  const turnOnWeather = async () => {
    setError(null);
    const { allowed, weather: w } = await startWeather();
    setProfile({ locationAsked: true, useWeather: allowed });
    if (!allowed) return setError(t.weatherDenied);
    if (!w) return setError(t.weatherLater);
    setWeather(w);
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
  const makePlanOutfit = async (own: Own = { only: ownOnly }) => {
    if (!todayPlan) return;
    if (planOutfit) return router.push({ pathname: '/result/[id]', params: { id: planOutfit } });
    const text = planText(todayPlan, { activity: t.planActivity, moodWord: t.emotionWord, today: t.planText });
    if (!(await mayMake(true))) return;
    setMaking('plan');
    const id = await generate(text, OCCASION_FOR[todayPlan.activity], null, undefined, mode, null, false, own);
    if (id) {
      markPlanUsed(todayPlan.date, id);
      router.push({ pathname: '/result/[id]', params: { id, ...(mode !== 'drawing' ? { auto: '1' } : {}) } });
    }
  };

  // from the wardrobe an outfit can be made without a feeling
  const feelingOptional = mode === 'wardrobe' || !!anchorItem;
  const submit = async (own: Own = { only: mode === 'wardrobe' && ownOnly }) => {
    const felt = !!text.trim();
    if (!(await mayMake(felt))) return; // a feeling needs the permission; what they wrote stays for the next press
    setMaking(felt ? null : 'plain');
    const id = await generate(text, occasion, todayStyle, anchorItem ? [anchorItem.id] : undefined, anchorItem ? 'wardrobe' : mode, pickedSeason, !!pickedSeason, own);
    if (id) {
      setText('');
      if (anchorItem) clearAnchor();
      router.push({ pathname: '/result/[id]', params: { id, ...(mode !== 'drawing' || anchorItem ? { auto: '1' } : {}) } });
    }
  };

  // "Cumartesi, 19 Aralık" / "Saturday, 19 December"
  const lc = locale === 'tr' ? 'tr-TR' : 'en-GB';
  const weekday = now.toLocaleDateString(lc, { weekday: 'long' });
  const today = `${weekday.charAt(0).toLocaleUpperCase(locale)}${weekday.slice(1)}, ${now.toLocaleDateString(lc, { day: 'numeric', month: 'long' })}`;

  // Evening question: today's outfit, after 17:00 (or when opened from the evening reminder)
  const isToday = !!lastMade && new Date(lastMade.createdAt).toDateString() === now.toDateString();
  const askEntry =
    isToday && lastMade && !lastMade.asked && lastMade.worn == null && !lastMade.feedback?.[lastMade.favorite ?? 0] && (now.getHours() >= 17 || ask === '1')
      ? lastMade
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

  const season = autoSeason(useWeather ? weather : null, now);
  const moods = useMemo(() => (last ? moodsOf(last.rec.emotions) : CALM_MOODS), [last]);
  const large = useLargeText();
  const narrow = width < 420;
  const heroH = insets.top + (narrow ? 340 : 380);

  return (
    <Screen
      edges={[]}
      nightHeight={heroH}
      fieldRoom={84} // the feelings under the text
      overlay={loading ? <DyeLoader plain={making === 'plain'} /> : null}
      footer={
        <Button
          label={!loading ? t.create : making === 'plain' ? t.readingPlain : t.reading}
          onPress={() => void submit()}
          loading={loading}
          disabled={!text.trim() && !feelingOptional}
        />
      }>
      {/* the night, with the latest feelings drawn as light under the question */}
      <View style={[styles.hero, { height: heroH }]}>
        <MoodLight
          moods={moods}
          seed={last ? seedOf(last.id) : 11}
          horizon={1.02}
          height={heroH}
          fadeTo={C.paper}
          paused={loading || sheet !== null || planShown} // something lies over it
          style={StyleSheet.absoluteFill}
        />
        {/* a larger question reaches down into the ribbons: dim them behind it */}
        {large && (
          <LinearGradient
            pointerEvents="none"
            colors={[withAlpha(C.nightTop, 0.85), withAlpha(C.nightTop, 0.7), withAlpha(C.nightTop, 0)]}
            locations={[0, 0.8, 1]}
            style={{ position: 'absolute', top: 0, left: 0, right: 0, height: heroH - 40 }}
          />
        )}
        <View style={{ marginTop: insets.top }}>
          <BrandBar tint={C.nightInk} />
        </View>
        <Txt v="smallSemi" color={C.nightMuted} style={styles.date}>
          {today}
        </Txt>
        <Txt v="question" color={C.nightInk} style={styles.title} accessibilityRole="header">
          {t.homeTitle}
        </Txt>
      </View>

      {/* what they feel, on a panel that rides over the night */}
      <Panel padded={false} style={styles.lift}>
        <TextInput
          keyboardAppearance={C.scheme}
          ref={input}
          value={text}
          onChangeText={(v) => {
            setText(v.slice(0, MAX));
            if (error) setError(null);
          }}
          placeholder={feelingOptional ? t.placeholderPlain : t.placeholder}
          placeholderTextColor={C.muted}
          multiline
          maxLength={MAX}
          autoComplete="off" // free text: no saved name or address here
          style={styles.input}
          accessibilityLabel={t.homeTitle}
          textAlignVertical="top"
        />
        {text.length > 0 && (
          <Txt v="tiny" color={C.muted} style={styles.counter}>
            {text.length} / {MAX}
          </Txt>
        )}
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          style={styles.quick}
          contentContainerStyle={styles.quickIn}
          accessibilityLabel={t.quickFeelings}>
          {EMOTIONS.map((k) => (
            <Chip key={k} dot={EMOTION_COLOR[k]} label={t.emotion[k]} onPress={() => addFeeling(k)} />
          ))}
        </ScrollView>
      </Panel>

      {anchorItem && (
        <Panel style={styles.anchor}>
          <Image
            source={{ uri: anchorItem.cutoutUri ?? anchorItem.photoUri }}
            style={styles.anchorPhoto}
            contentFit={anchorItem.cutoutUri ? 'contain' : 'cover'}
          />
          <View style={{ flex: 1 }}>
            <Txt v="tiny" color={C.muted}>
              {t.anchorText}
            </Txt>
            <Txt v="title" numberOfLines={1}>
              {anchorItem.name}
            </Txt>
          </View>
          <Pressable accessibilityRole="button" accessibilityLabel={t.cancel} onPress={clearAnchor} style={styles.anchorX}>
            <Feather name="x" size={18} color={C.muted} />
          </Pressable>
        </Panel>
      )}

      {/* asked once, on the first cool day: should cold-weather outfits get a coat or jacket? */}
      {useWeather && weather && weather.temp_c <= 15 && outerwear == null && (
        <Panel style={styles.ask}>
          <View accessibilityLiveRegion="polite">
            <Txt v="title">{t.outerwearQ}</Txt>
            <Txt v="small" color={C.muted} style={{ marginTop: 4 }}>
              {t.outerwearHint}
            </Txt>
          </View>
          <View style={styles.askRow}>
            <Chip label={t.yes} onPress={() => setProfile({ outerwear: true })} />
            <Chip label={t.no} onPress={() => setProfile({ outerwear: false })} />
          </View>
        </Panel>
      )}

      {askEntry && (
        <Panel style={styles.ask}>
          <Txt v="title">{t.askTitle}</Txt>
          <Txt v="small" color={C.muted} numberOfLines={2} style={{ marginTop: 4 }}>
            {askEntry.rec.outfits[askEntry.favorite ?? 0]?.title} · {t.askHint}
          </Txt>
          <View style={styles.askRow}>
            <Chip label={t.askGood} onPress={() => answer('good')} />
            <Chip label={t.askOk} onPress={() => answer('ok')} />
            <Chip label={t.askBad} onPress={() => answer('bad')} />
            <Chip label={t.askNotWorn} onPress={() => answer('skip')} />
          </View>
        </Panel>
      )}
      {thanks && !askEntry && (
        <Txt v="small" color={C.muted} style={styles.note} accessibilityLiveRegion="polite">
          {t.askThanks}
        </Txt>
      )}

      {todayPlan && (
        <Panel style={styles.ask}>
          <Txt v="title" accessibilityRole="header">
            {planLine(t.planToday, t.planActivity[todayPlan.activity], useWeather ? weather?.temp_c : null)}
          </Txt>
          {(todayPlan.mood || todayPlan.note) && (
            <Txt v="small" color={C.muted} numberOfLines={2} style={{ marginTop: 4 }}>
              {[todayPlan.mood ? t.emotion[todayPlan.mood] : null, todayPlan.note].filter(Boolean).join(' · ')}
            </Txt>
          )}
          <Button
            label={planOutfit ? t.planSee : t.create}
            onPress={() => void makePlanOutfit()}
            loading={loading}
            kind={planOutfit ? 'ghost' : 'primary'}
            style={{ marginTop: S.md }}
          />
        </Panel>
      )}

      {/* how the outfit is made: look, occasion, style, weather */}
      <Panel style={styles.settings}>
        <ModePicker
          value={mode}
          locks={{ real: byPoint ? t.renderPoint : tier === 'free' ? t.freeWeekly : undefined, wardrobe: canUseWardrobe ? undefined : t.modeLockedPlus }}
          onPick={pickMode}
          below={
            mode === 'wardrobe' ? (
              <View style={styles.own}>
                <View style={{ flex: 1 }}>
                  <Txt v="title">{t.ownOnly}</Txt>
                  <Txt v="small" color={C.muted}>
                    {ownOnly ? t.ownOnlyOn : t.ownOnlyOff}
                  </Txt>
                </View>
                <Toggle value={ownOnly} onChange={(v) => setProfile({ ownOnly: v })} label={t.ownOnly} />
              </View>
            ) : undefined
          }
        />
        <View style={{ marginTop: S.lg }}>
          <OptionRow label={t.occasionLabel} value={t.occasion[occasion]} onPress={() => setSheet('occasion')} />
          <OptionRow label={t.styleLabel} value={styleName(todayStyle, t)} onPress={() => setSheet('style')} />
          <View style={styles.day}>
            {!useWeather ? (
              <View style={styles.dayHalf}>
                <OptionRow label={t.weatherLabel} value={t.offShort} action={t.weatherTurnOn} onPress={turnOnWeather} />
              </View>
            ) : weather ? (
              <View style={[styles.dayHalf, styles.weatherRow]} accessible accessibilityLabel={`${t.weatherLabel}: ${weather.temp_c}°, ${t.condition[weather.condition]}`}>
                <Txt v="label" color={C.muted}>
                  {t.weatherLabel}
                </Txt>
                <View style={styles.weatherValue}>
                  <Feather
                    name={weather.condition === 'rain' ? 'cloud-rain' : weather.condition === 'clear' ? 'sun' : weather.condition === 'snow' ? 'cloud-snow' : 'cloud'}
                    size={18}
                    color={C.muted}
                  />
                  <Txt v="title" style={{ flexShrink: 1 }}>
                    {weather.temp_c}°C · {t.condition[weather.condition]}
                  </Txt>
                </View>
              </View>
            ) : null}
            <View style={styles.dayHalf}>
              <OptionRow
                label={pickedSeason ? t.seasonLabel : t.seasonAutoLabel}
                value={t.season[pickedSeason ?? season]}
                onPress={() => setSheet('season')}
              />
            </View>
          </View>
          {useWeather && weather && <WeatherCredit style={styles.credit} />}
        </View>
      </Panel>
      <Sheet visible={sheet === 'season'} onClose={closeSheet} title={t.chooseSeason}>
        <SeasonPicker
          value={pickedSeason ?? season}
          auto={season}
          onPick={(s) => {
            setPickedSeason(s === season ? null : s);
            closeSheet();
          }}
        />
      </Sheet>
      <ClosetWarning
        notice={warning}
        onClose={() => setWarning(null)}
        onFill={() => void (making === 'plan' ? makePlanOutfit({}) : submit({}))}
        onAnyway={() => void (making === 'plan' ? makePlanOutfit({ only: true, anyway: true }) : submit({ only: true, anyway: true }))}
        onChange={setSheet}
      />
      <Sheet visible={sheet === 'occasion'} onClose={closeSheet} title={t.chooseOccasion}>
        <OccasionPicker
          value={occasion}
          onPick={(o) => {
            setOccasion(o);
            closeSheet();
          }}
        />
      </Sheet>
      <Sheet visible={sheet === 'style'} onClose={closeSheet} title={t.chooseStyle}>
        <ScrollView showsVerticalScrollIndicator={false}>
          <TodayStylePicker
            value={todayStyle}
            mine={myStyles}
            onPick={(v) => {
              setTodayStyle(v);
              closeSheet();
            }}
          />
        </ScrollView>
      </Sheet>

      {error && (
        <View style={styles.error} accessibilityLiveRegion="polite">
          <Feather name="alert-circle" size={16} color={C.danger} />
          <Txt v="small" color={C.danger} style={{ flex: 1 }}>
            {error}
          </Txt>
        </View>
      )}
      {(errorCode === 'daily' || errorCode === 'month') && tier !== 'plus' && (
        <Button label={t.upgrade} kind="ghost" onPress={() => router.push('/paywall')} style={styles.upgrade} />
      )}

      {/* the latest outfits, a swipe away; hidden until there is one */}
      <RecentOutfits width={narrow ? 148 : 164} />

      <View style={styles.links}>
        <Pressable
          accessibilityRole="button"
          onPress={() => setPlanOpen(true)}
          style={({ pressed }) => [styles.line, pressed && { opacity: 0.7 }]}>
          <Feather name="sunrise" size={20} color={C.ink} />
          <View style={{ flex: 1 }}>
            <Txt v="label" color={C.muted}>
              {tomorrowPlan || nextPlan ? t.planEdit : t.planWhat}
            </Txt>
            <Txt v="title" numberOfLines={1}>
              {tomorrowPlan
                ? fmt(t.planUpcoming, { day: t.planTomorrowDay, activity: t.planActivity[tomorrowPlan.activity] })
                : t.planTomorrow}
            </Txt>
          </View>
          <Feather name="chevron-right" size={22} color={C.muted} />
        </Pressable>
        {discoverOpen && (<Pressable accessibilityRole="button" onPress={() => router.navigate('/discover')} style={({ pressed }) => [styles.line, pressed && { opacity: 0.7 }]}>
          <Feather name="compass" size={20} color={C.ink} />
          <View style={{ flex: 1 }}>
            <Txt v="label" color={C.muted}>
              {t.discover}
            </Txt>
            <Txt v="title" numberOfLines={2}>
              {t.discoverRow}
            </Txt>
          </View>
          <Feather name="chevron-right" size={22} color={C.muted} />
        </Pressable>)}
        {last && <ChallengesRow />}
      </View>
      <PlannerSheet visible={planShown} onClose={closePlan} />
      <ChallengeCheer quiet={loading || sheet !== null || planShown} />

      {/* ask to install only once they've seen what Sensea does */}
      {last && (
        <View style={styles.wrap}>
          <InstallHint />
        </View>
      )}
    </Screen>
  );
}

/** "Son kombinler": the last six outfits sideways, then "All" (My outfits). */
function RecentOutfits({ width }: { width: number }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const entries = useStore((s) => s.entries);
  const recent = useMemo(() => allOutfits(entries).slice(0, 6), [entries]);
  if (!recent.length) return null;
  return (
    <View style={{ marginTop: S.xxl }}>
      <View style={[styles.wrap, styles.recentHead]}>
        <Txt v="h2" accessibilityRole="header">
          {t.recentOutfits}
        </Txt>
        <Pressable accessibilityRole="button" onPress={() => router.push('/saved')} style={styles.linkHit}>
          <Txt v="smallSemi" style={styles.link}>
            {t.outfitsAll}
          </Txt>
        </Pressable>
      </View>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginHorizontal: -S.gutter }} contentContainerStyle={styles.recentIn}>
        {recent.map((r) => (
          <OutfitCard
            key={`${r.entry.id}:${r.index}`}
            item={r}
            width={width}
            compact
            onPress={() => router.push(outfitHref(r))}
          />
        ))}
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={t.seeAll}
          onPress={() => router.push('/saved')}
          style={({ pressed }) => [styles.recentAll, { width: Math.round(width * 0.7) }, pressed && { opacity: 0.7 }]}>
          <Feather name="grid" size={20} color={C.ink} />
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
  if (!w.list.length) return null; // chosen a moment after the app opens
  const next = w.list.find((c) => !c.done);
  return (
    <Pressable
      accessibilityRole="button"
      onPress={() => router.push('/challenges')}
      style={({ pressed }) => [styles.line, pressed && { opacity: 0.7 }]}>
      <View style={styles.dots}>
        {w.list.map((c) => (
          <View key={c.key} style={[styles.dot, c.done && { backgroundColor: C.accent, borderColor: C.accent }]} />
        ))}
      </View>
      <View style={{ flex: 1 }}>
        <Txt v="label" color={C.muted}>
          {t.challengesRow} · {w.done}/3
        </Txt>
        <Txt v="title" numberOfLines={2}>
          {next ? t.challenge[next.key] : t.challengesAll}
        </Txt>
      </View>
      <Feather name="chevron-right" size={22} color={C.muted} />
    </Pressable>
  );
}

const useStyles = makeStyles((C) => StyleSheet.create({
  own: { flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.md, minHeight: 44 },
  hero: { marginHorizontal: -S.gutter, paddingHorizontal: S.gutter, overflow: 'hidden' },
  date: { marginTop: S.lg },
  title: { marginTop: S.sm, maxWidth: 330 },
  lift: { marginTop: -S.xxl, zIndex: 2 },
  input: {
    minHeight: 120,
    paddingHorizontal: S.lg,
    paddingTop: S.lg,
    paddingBottom: S.sm,
    color: C.ink,
    ...T.input,
  },
  counter: { position: 'absolute', right: S.lg, top: 120 - 20 },
  quick: { marginTop: S.xs },
  quickIn: { gap: 8, paddingHorizontal: S.lg, paddingTop: S.sm, paddingBottom: S.lg },
  anchor: { marginTop: S.lg, flexDirection: 'row', alignItems: 'center', gap: S.md, padding: 10 },
  anchorPhoto: { width: 52, height: 60, borderRadius: R.board, backgroundColor: C.board },
  anchorX: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center' },
  ask: { marginTop: S.lg },
  askRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md },
  note: { marginTop: S.md },
  settings: { marginTop: S.lg },
  day: { flexDirection: 'row', gap: S.lg },
  dayHalf: { flex: 1, minWidth: 0 },
  weatherRow: { minHeight: 60, justifyContent: 'center', paddingVertical: S.sm, borderTopWidth: 1, borderTopColor: C.rule, gap: 2 },
  credit: { paddingBottom: S.sm },
  weatherValue: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  error: { flexDirection: 'row', gap: 8, alignItems: 'center', marginTop: S.lg },
  upgrade: { marginTop: S.md },
  wrap: {},
  recentHead: { flexDirection: 'row', alignItems: 'baseline', justifyContent: 'space-between' },
  linkHit: { minHeight: 44, justifyContent: 'center', paddingLeft: S.md },
  link: { textDecorationLine: 'underline', textDecorationColor: C.rule },
  recentIn: { gap: 12, paddingHorizontal: S.gutter, paddingTop: S.md, paddingBottom: S.lg },
  recentAll: {
    borderRadius: R.card,
    borderWidth: 1,
    borderColor: C.rule,
    alignItems: 'center',
    justifyContent: 'center',
    gap: S.sm,
  },
  links: { marginTop: S.xl, borderBottomWidth: 1, borderBottomColor: C.rule },
  line: { flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 64, paddingVertical: S.sm, borderTopWidth: 1, borderTopColor: C.rule },
  dots: { width: 20, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 3 },
  dot: { width: 6, height: 6, borderRadius: 3, borderWidth: 1, borderColor: C.muted },
}));
