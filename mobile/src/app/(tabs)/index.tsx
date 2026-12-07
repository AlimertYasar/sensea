import Feather from '@expo/vector-icons/Feather';
import type React from 'react';
import { Image } from 'expo-image';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, TextInput, useWindowDimensions, View } from 'react-native';
import Svg, { Defs, RadialGradient, Rect, Stop } from 'react-native-svg';

import { DyeLoader } from '@/components/DyeLoader';
import { InstallHint } from '@/components/InstallHint';
import { MoodSwatch } from '@/components/MoodSwatch';
import { Button, Chip, Screen, tap, Txt } from '@/components/ui';
import { EMOTION_COLOR, EMOTIONS, OCCASIONS, STYLES } from '@/lib/catalog';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { useStore } from '@/lib/store';
import { F, R, S, makeStyles, useColors } from '@/lib/theme';
import type { EmotionKey, Occasion, Style, Weather } from '@/lib/types';
import { useGenerate, wardrobeReady } from '@/lib/useGenerate';
import { getWeather } from '@/lib/weather';

const MAX = 600;

export default function Home() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const name = useStore((s) => s.profile.name);
  const [open, setOpen] = useState<null | 'occasion' | 'style'>(null);
  const small = useWindowDimensions().width < 380; // iPhone SE / mini
  const useWeather = useStore((s) => s.profile.useWeather);
  const last = useStore((s) => s.entries[0]);
  const [text, setText] = useState('');
  const [occasion, setOccasion] = useState<Occasion>('everyday');
  const [todayStyle, setTodayStyle] = useState<Style | null>(null); // null = my saved style blend
  const myStyles = useStore((s) => s.profile.styles);
  const [weather, setWeather] = useState<Weather | null>(null);
  const { generate, loading, error, errorCode, setError } = useGenerate();
  const tier = useStore((s) => s.tier);
  const wardrobe = useStore((s) => s.wardrobe);
  const useWardrobe = useStore((s) => s.profile.useWardrobe);
  const setProfile = useStore((s) => s.setProfile);
  const canUseWardrobe = tier === 'plus' && wardrobeReady(wardrobe);
  const { anchor } = useLocalSearchParams<{ anchor?: string }>();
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

  const addFeeling = (k: EmotionKey) => {
    const word = t.emotionWord[k];
    setError(null);
    setText((prev) => {
      if (prev.toLocaleLowerCase(locale).includes(word)) return prev;
      const base = prev.trim();
      return (base ? `${base}${/[.!?…,]$/.test(base) ? ' ' : ', '}${word}` : word.charAt(0).toLocaleUpperCase(locale) + word.slice(1)).slice(0, MAX);
    });
  };

  const submit = async () => {
    const id = await generate(text, occasion, todayStyle, anchorItem ? [anchorItem.id] : undefined);
    if (id) {
      setText('');
      if (anchorItem) clearAnchor();
      router.push({ pathname: '/result/[id]', params: { id } });
    }
  };

  const today = new Date().toLocaleDateString(locale === 'tr' ? 'tr-TR' : 'en-GB', { weekday: 'long', day: 'numeric', month: 'long' });

  const initial = (name || 'S').trim().charAt(0).toLocaleUpperCase(locale);
  const styleText = todayStyle ? t.style[todayStyle] : `${t.myStyle} (${myStyles.map((st) => t.style[st]).join(' + ')})`;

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
            <Feather name="layers" size={20} color={C.text} />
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

      <Txt v="smallSemi" color={C.textDim} style={{ marginTop: S.xl }}>
        {name ? fmt(t.helloName, { name }) : t.hello} · {today}
      </Txt>
      <Txt v="hero" style={[styles.title, small && { fontSize: 34, lineHeight: 37, letterSpacing: -1 }]} accessibilityRole="header">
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

      <SelectRow
        label={t.occasionLabel}
        value={t.occasion[occasion]}
        open={open === 'occasion'}
        onToggle={() => setOpen(open === 'occasion' ? null : 'occasion')}>
        {OCCASIONS.map((o) => (
          <Chip
            key={o}
            label={t.occasion[o]}
            selected={occasion === o}
            onPress={() => {
              setOccasion(o);
              setOpen(null);
            }}
          />
        ))}
      </SelectRow>

      <SelectRow
        label={t.styleLabel}
        value={styleText}
        open={open === 'style'}
        onToggle={() => setOpen(open === 'style' ? null : 'style')}>
        <Chip
          label={t.myStyle}
          selected={todayStyle === null}
          onPress={() => {
            setTodayStyle(null);
            setOpen(null);
          }}
        />
        {STYLES.map((st) => (
          <Chip
            key={st}
            label={t.style[st]}
            selected={todayStyle === st}
            onPress={() => {
              setTodayStyle(st);
              setOpen(null);
            }}
          />
        ))}
      </SelectRow>

      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        style={styles.quick}
        contentContainerStyle={{ gap: 8, paddingRight: S.gutter }}
        accessibilityLabel={t.quickFeelings}>
        {EMOTIONS.map((k) => (
          <Chip key={k} plus label={t.emotion[k]} onPress={() => addFeeling(k)} />
        ))}
      </ScrollView>

      {canUseWardrobe && (
        <View style={{ marginTop: S.md, flexDirection: 'row' }}>
          <Chip
            label={t.useMyWardrobe}
            selected={useWardrobe}
            onPress={() => setProfile({ useWardrobe: !useWardrobe })}
          />
        </View>
      )}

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

      {/* ask to install only once they've seen what Sensea does */}
      {last && <InstallHint />}
    </Screen>
  );
}

/** "Etkinlik: İş ⌄" — a quiet line that opens its choices underneath. */
function SelectRow({
  label,
  value,
  open,
  onToggle,
  children,
}: {
  label: string;
  value: string;
  open: boolean;
  onToggle: () => void;
  children: React.ReactNode;
}) {
  const C = useColors();
  const styles = useStyles();
  return (
    <View style={styles.selectWrap}>
      <Pressable
        accessibilityRole="button"
        accessibilityState={{ expanded: open }}
        accessibilityLabel={`${label}: ${value}`}
        onPress={() => {
          tap();
          onToggle();
        }}
        style={({ pressed }) => [styles.row, { borderTopWidth: 0 }, pressed && { opacity: 0.7 }]}>
        <Txt v="body" color={C.textDim}>
          {label}:
        </Txt>
        <Txt v="bodySemi" numberOfLines={1} style={{ flexShrink: 1 }}>
          {value}
        </Txt>
        <Feather name={open ? 'chevron-up' : 'chevron-down'} size={18} color={C.text} />
      </Pressable>
      {open && <View style={styles.options}>{children}</View>}
    </View>
  );
}

const useStyles = makeStyles((C) => StyleSheet.create({
  glow: { position: 'absolute', top: -140, right: -170, width: 420, height: 420 },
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
    fontSize: 18,
    lineHeight: 27,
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
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    minHeight: 54,
    borderTopWidth: 1,
    borderTopColor: C.line,
  },
  selectWrap: { borderTopWidth: 1, borderTopColor: C.line },
  options: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, paddingBottom: S.md },
  quick: { marginTop: S.sm, marginRight: -S.gutter, paddingTop: S.md, borderTopWidth: 1, borderTopColor: C.line },
  error: { flexDirection: 'row', gap: 8, alignItems: 'center', marginTop: S.lg },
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
