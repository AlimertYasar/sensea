import Feather from '@expo/vector-icons/Feather';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useRef, useState } from 'react';
import {
  Animated,
  Easing,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  useWindowDimensions,
  View,
  type NativeScrollEvent,
  type NativeSyntheticEvent,
  type ScrollViewInstance,
} from 'react-native';
import { useReducedMotion } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { fmt, useLocale, useT } from '@/lib/i18n';
import type { MoodColor } from '@/lib/moodLight';
import { useStore } from '@/lib/store';
import { DARK, F, R, makeStyles, useColors, withAlpha } from '@/lib/theme';
import { MoodLight } from './MoodLight';
import { tap, Txt } from './ui';

// The first thing a new user sees: three pages on a single dark night canvas.
// Always dark regardless of the phone's appearance setting; no theme toggle here.
// Light transforms from feeling (1) -> wardrobe (2) -> try on a model (3).

const PAGES = 3;
const BAR = 56;
const GUTTER = 24;
const STAGE_W = 390;
const STAGE_H = 440;
const BASE_TOP = 47;

// Spec palette (always dark; reuses DARK tokens where they match identically).
const NIGHT_TOP = DARK.nightTop; // #02040C
const NIGHT_MID = '#0A1526';
const NIGHT_LOW = DARK.paper; // #040810
const INK = DARK.nightInk; // #EFEBE2
const INK2 = DARK.ink2; // #D5D0C7
const MUTED = DARK.nightMuted; // #A9B2BE
const AMBER = DARK.accent; // #EDB980
const ON_AMBER = DARK.accentInk; // #201307
const INACTIVE = '#4A5665';
const TILE_OFF_BG = '#0B1320';
const TILE_OFF_BORDER = DARK.rule; // #1F2732
const TILE_ADD_BG = '#070D18';
const TILE_ON_GRAD = ['#344153', '#1E2836'] as const;
const MINI_GRAD = ['#3A4759', '#222D3B'] as const;

const PAGE_LIGHTS: { colors: MoodColor[]; horizon: number; seed: number }[] = [
  {
    colors: [
      { color: '#8B85FF', share: 0.6 },
      { color: '#A59DC0', share: 0.4 },
    ],
    horizon: 0.45,
    seed: 11,
  },
  {
    colors: [
      { color: '#A9D3E6', share: 0.6 },
      { color: '#FFC93C', share: 0.4 },
    ],
    horizon: 0.4,
    seed: 23,
  },
  {
    colors: [
      { color: '#FF7A2F', share: 0.4 },
      { color: '#FFC93C', share: 0.3 },
      { color: '#8B85FF', share: 0.3 },
    ],
    horizon: 0.4,
    seed: 37,
  },
];

const MODEL_WOMAN_1 = require('../../assets/intro/kadin-1.webp');
const MODEL_MAN_1 = require('../../assets/intro/erkek-1.webp');
const MODEL_WOMAN_2 = require('../../assets/intro/kadin-2.webp');
const MODEL_MAN_2 = require('../../assets/intro/erkek-2.webp');

const GARMENTS = {
  kaban: require('../../assets/intro/kaban.webp'),
  blazer: require('../../assets/intro/blazer.webp'),
  kazak: require('../../assets/intro/kazak.webp'),
  gomlek: require('../../assets/intro/gomlek.webp'),
  pantolon: require('../../assets/intro/pantolon.webp'),
  jean: require('../../assets/intro/jean.webp'),
  sneaker: require('../../assets/intro/sneaker.webp'),
  loafer: require('../../assets/intro/loafer.webp'),
} as const;

type PieceKey = keyof typeof GARMENTS;

const WARDROBE_GRID: { key: PieceKey; selected: boolean }[] = [
  { key: 'kaban', selected: true },
  { key: 'blazer', selected: false },
  { key: 'kazak', selected: true },
  { key: 'gomlek', selected: false },
  { key: 'pantolon', selected: true },
  { key: 'jean', selected: false },
  { key: 'sneaker', selected: false },
  { key: 'loafer', selected: true },
];

const PICKED: PieceKey[] = ['kaban', 'kazak', 'pantolon', 'loafer'];

export function Intro({
  page,
  onPage,
  onSkip,
  onQuiz,
  onLater,
  onLogin,
}: {
  page: number;
  onPage: (n: number) => void;
  /** "Skip" on the first pages */
  onSkip: () => void;
  /** "Find my style" on page 3 */
  onQuiz: () => void;
  /** "Later" on page 3: the quiz is not offered again */
  onLater: () => void;
  /** "Log in" in the top right; hidden when signed in */
  onLogin?: () => void;
}) {
  const t = useT();
  const still = useReducedMotion();
  // The size of this screen, not of the window: on a computer the app sits in a phone-sized frame.
  const win = useWindowDimensions();
  const [{ width, height }, setSize] = useState({ width: win.width, height: win.height });
  const w = width;
  const insets = useSafeAreaInsets();
  const [footerH, setFooterH] = useState(294);
  const scroller = useRef<ScrollViewInstance>(null);

  // Remember initial page and never feed `page` back into contentOffset during swipes.
  const [start] = useState(page);
  const open = useRef(page);
  useEffect(() => {
    if (w > 0) scroller.current?.scrollTo({ x: open.current * w, animated: false });
  }, [w]);

  // Hold the background light still while swiping so the gesture stays smooth.
  const [moving, setMoving] = useState(false);
  const settle = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(
    () => () => {
      if (settle.current) clearTimeout(settle.current);
    },
    [],
  );

  // Crossfade each page's light layer (~0.5s).
  const [lightOpacity] = useState(() => [
    new Animated.Value(page === 0 ? 1 : 0),
    new Animated.Value(page === 1 ? 1 : 0),
    new Animated.Value(page === 2 ? 1 : 0),
  ]);

  useEffect(() => {
    const anims = lightOpacity.map((v, i) =>
      Animated.timing(v, {
        toValue: i === page ? 1 : 0,
        duration: still ? 0 : 500,
        easing: Easing.bezier(0.2, 0.8, 0.2, 1),
        useNativeDriver: true,
      }),
    );
    const group = Animated.parallel(anims);
    group.start();
    return () => group.stop();
  }, [page, still, lightOpacity]);

  const go = (n: number) => {
    const clamped = Math.max(0, Math.min(PAGES - 1, n));
    if (w > 0) scroller.current?.scrollTo({ x: clamped * w, animated: !still });
  };

  const onScroll = (e: NativeSyntheticEvent<NativeScrollEvent>) => {
    const lw = e.nativeEvent.layoutMeasurement.width;
    if (!lw) return;
    const n = Math.max(0, Math.min(PAGES - 1, Math.round(e.nativeEvent.contentOffset.x / lw)));
    if (n !== open.current) {
      open.current = n;
      onPage(n);
    }
    if (!moving) setMoving(true);
    if (settle.current) clearTimeout(settle.current);
    settle.current = setTimeout(() => setMoving(false), 160);
  };

  const bottomPad = Math.max(30, insets.bottom);
  const availH = Math.max(260, height - insets.top - BAR - footerH);
  // Spec scaling formula on normal/tall phones; shrinks cleanly on shorter screens so nothing clips.
  const specScale = Math.min(width / STAGE_W, Math.max(1, (height - 404) / STAGE_H));
  const scale = availH < STAGE_H ? Math.min(width / STAGE_W, availH / STAGE_H) : specScale;
  const stageLeft = (width - STAGE_W * scale) / 2;

  const copy = [
    { title: t.obTitle1, body: t.obBody1 },
    { title: t.introWardrobeTitle, body: t.introWardrobeBody },
    { title: t.introTryTitle, body: t.introTryBody },
  ][page] ?? { title: t.obTitle1, body: t.obBody1 };

  const last = page === PAGES - 1;
  const topShadeExtraH = insets.top + (238 - BASE_TOP);
  const topShadeBaseH = insets.top + (158 - BASE_TOP);

  return (
    <View
      style={styles.root}
      onLayout={(e) => {
        const next = e.nativeEvent.layout;
        if (next.width > 0 && next.height > 0 && (next.width !== width || next.height !== height)) setSize({ width: next.width, height: next.height });
      }}>
      <StatusBar style="light" />

      {/* Shared night sky behind all pages */}
      <LinearGradient
        colors={[NIGHT_TOP, NIGHT_MID, NIGHT_LOW, NIGHT_LOW]}
        locations={[0, 0.45, 0.72, 1]}
        style={StyleSheet.absoluteFill}
        pointerEvents="none"
      />

      {/* Crossfading light ribbons per page */}
      {PAGE_LIGHTS.map((cfg, i) => (
        <Animated.View
          key={i}
          pointerEvents="none"
          accessibilityElementsHidden
          importantForAccessibility="no-hide-descendants"
          style={[StyleSheet.absoluteFill, { opacity: lightOpacity[i] }]}>
          <MoodLight
            moods={[]}
            colors={cfg.colors}
            fourLayer
            transparent
            noGrain
            seed={cfg.seed}
            horizon={cfg.horizon}
            height={height}
            animate={!still}
            // paused, not `animate={false}`: that draws the first frame again, a visible jump while the light fades out
            paused={moving || i !== page}
            style={StyleSheet.absoluteFill}
          />
        </Animated.View>
      ))}

      {/* Top shade: keeps ribbons out of the top bar (and out of page 1's quote) */}
      <LinearGradient
        colors={[NIGHT_TOP, withAlpha(NIGHT_TOP, 0)]}
        style={[styles.topShade, { height: topShadeBaseH }]}
        pointerEvents="none"
      />
      <Animated.View style={[styles.topShade, { height: topShadeExtraH, opacity: lightOpacity[0] }]} pointerEvents="none">
        <LinearGradient colors={[NIGHT_TOP, withAlpha(NIGHT_TOP, 0)]} style={StyleSheet.absoluteFill} />
      </Animated.View>

      {/* Bottom shade: clear #040810 behind heading, body, and controls */}
      <LinearGradient
        colors={[withAlpha(NIGHT_LOW, 0), NIGHT_LOW, NIGHT_LOW]}
        locations={[0.5, 0.68, 1]}
        style={StyleSheet.absoluteFill}
        pointerEvents="none"
      />

      {/* Horizontal paging stage layer (extends behind the bottom text so page 1 legs melt into night) */}
      {w > 0 && (
        <ScrollView
          ref={scroller}
          horizontal
          pagingEnabled
          bounces={false}
          contentOffset={{ x: start * w, y: 0 }}
          showsHorizontalScrollIndicator={false}
          scrollEventThrottle={16}
          onScroll={onScroll}
          style={[styles.scroller, { top: insets.top + BAR, bottom: 0 }]}>
          {/* Page 1: Feeling */}
          <View
            style={{ width: w, height: height - insets.top - BAR, overflow: 'hidden' }}
            aria-hidden={page !== 0}
            accessibilityElementsHidden={page !== 0}
            importantForAccessibility={page === 0 ? 'auto' : 'no-hide-descendants'}>
            <View
              style={{
                position: 'absolute',
                left: stageLeft,
                top: 0,
                width: STAGE_W,
                height: height - insets.top - BAR,
                transformOrigin: 'top left',
                transform: [{ scale }],
              }}>
              <FeelingStage />
            </View>
          </View>

          {/* Page 2: Wardrobe */}
          <View
            style={{ width: w, height: height - insets.top - BAR, overflow: 'hidden' }}
            aria-hidden={page !== 1}
            accessibilityElementsHidden={page !== 1}
            importantForAccessibility={page === 1 ? 'auto' : 'no-hide-descendants'}>
            <View
              style={{
                position: 'absolute',
                left: stageLeft,
                top: 0,
                width: STAGE_W,
                height: STAGE_H,
                transformOrigin: 'top left',
                transform: [{ scale }],
              }}>
              <WardrobeStage />
            </View>
          </View>

          {/* Page 3: Try on */}
          <View
            style={{ width: w, height: height - insets.top - BAR, overflow: 'hidden' }}
            aria-hidden={page !== 2}
            accessibilityElementsHidden={page !== 2}
            importantForAccessibility={page === 2 ? 'auto' : 'no-hide-descendants'}>
            <View
              style={{
                position: 'absolute',
                left: stageLeft,
                top: 0,
                width: STAGE_W,
                height: STAGE_H,
                transformOrigin: 'top left',
                transform: [{ scale }],
              }}>
              <TryOnStage />
            </View>
          </View>
        </ScrollView>
      )}

      {/* Fixed top bar */}
      <View style={[styles.topBar, { marginTop: insets.top }]} pointerEvents="box-none">
        <IntroLangSwitch />
        <View style={styles.brandWrap} pointerEvents="none">
          <Txt style={styles.brand} color={INK} maxFontSizeMultiplier={1.15}>
            SENSEA
          </Txt>
        </View>
        {onLogin ? (
          <Pressable
            accessibilityRole="button"
            onPress={() => {
              tap();
              onLogin();
            }}
            style={({ pressed }) => [styles.loginBtn, pressed && { opacity: 0.65 }]}>
            <Txt style={styles.textBtnTxt} color={INK} maxFontSizeMultiplier={1.2}>
              {t.introLogin}
            </Txt>
          </Pressable>
        ) : (
          <View style={styles.loginSpacer} />
        )}
      </View>

      {/* Fixed bottom block (bottom-to-top spec order; no Premium Plus note) */}
      <View
        style={[styles.footer, { paddingBottom: bottomPad }]}
        pointerEvents="box-none"
        onLayout={(e) => {
          const h = Math.ceil(e.nativeEvent.layout.height);
          if (h > 0 && Math.abs(h - footerH) > 2) setFooterH(h);
        }}>
        {/* touches go through the words and the space around the dots to the pages, so a swipe can start there too */}
        <View style={styles.words} pointerEvents="none">
          <Txt style={styles.heading} color={INK} accessibilityRole="header" maxFontSizeMultiplier={1.2}>
            {copy.title}
          </Txt>
          <Txt style={styles.desc} color={MUTED} maxFontSizeMultiplier={1.35}>
            {copy.body}
          </Txt>
        </View>

        <View style={styles.dotsRow} pointerEvents="box-none">
          <View style={styles.dots} pointerEvents="box-none">
            {Array.from({ length: PAGES }, (_, i) => (
              <Pressable
                key={i}
                accessibilityRole="button"
                accessibilityLabel={fmt(t.introPage, { n: i + 1 })}
                accessibilityState={{ selected: i === page }}
                aria-current={i === page}
                onPress={() => {
                  tap();
                  go(i);
                }}
                style={styles.dotHit}>
                <View style={[styles.dot, i === page && styles.dotOn]} />
              </Pressable>
            ))}
          </View>
        </View>

        <Pressable
          accessibilityRole="button"
          onPress={() => {
            tap();
            if (last) onQuiz();
            else go(page + 1);
          }}
          style={({ pressed }) => [styles.primaryBtn, pressed && { opacity: 0.88 }]}>
          <Txt style={styles.primaryBtnTxt} color={ON_AMBER} maxFontSizeMultiplier={1.2}>
            {last ? t.introFindStyle : t.next}
          </Txt>
        </Pressable>

        <Pressable
          accessibilityRole="button"
          onPress={() => {
            tap();
            if (last) onLater();
            else onSkip();
          }}
          style={({ pressed }) => [styles.skipBtn, pressed && { opacity: 0.65 }]}>
          <Txt style={styles.textBtnTxt} color={INK2} maxFontSizeMultiplier={1.2}>
            {last ? t.introStyleLater : t.introSkip}
          </Txt>
        </Pressable>
      </View>
    </View>
  );
}

/** Underlined TR / EN switch for the intro top bar. */
function IntroLangSwitch() {
  const locale = useLocale();
  const setProfile = useStore((s) => s.setProfile);
  return (
    <View style={styles.introLang} accessibilityRole="tablist">
      {(['tr', 'en'] as const).map((l, idx) => {
        const on = locale === l;
        return (
          <Pressable
            key={l}
            accessibilityRole="tab"
            accessibilityState={{ selected: on }}
            aria-selected={on}
            accessibilityLabel={l === 'tr' ? 'Türkçe' : 'English'}
            onPress={() => {
              tap();
              setProfile({ locale: l });
            }}
            style={[styles.introLangBtn, idx === 0 && styles.introLangFirst]}>
            <View style={styles.introLangInner}>
              <Txt
                style={[styles.introLangTxt, on && styles.introLangTxtOn]}
                color={on ? INK : MUTED}
                maxFontSizeMultiplier={1.15}>
                {l.toUpperCase()}
              </Txt>
              {on && <View style={styles.introLangLine} />}
            </View>
          </Pressable>
        );
      })}
    </View>
  );
}

/** TR / EN switch kept for WelcomeFrame and other screens. */
export function LanguageSwitch({ night }: { night?: boolean }) {
  const C = useColors();
  const styles = useLangStyles();
  const locale = useLocale();
  const setProfile = useStore((s) => s.setProfile);
  return (
    <View style={[styles.lang, night && styles.langNight]} accessibilityRole="tablist">
      {(['tr', 'en'] as const).map((l) => {
        const on = locale === l;
        return (
          <Pressable
            key={l}
            accessibilityRole="tab"
            accessibilityState={{ selected: on }}
            aria-selected={on}
            accessibilityLabel={l === 'tr' ? 'Türkçe' : 'English'}
            onPress={() => setProfile({ locale: l })}
            style={[styles.langHit, l === 'tr' ? { marginLeft: -8, paddingLeft: 8 } : { marginRight: -8, paddingRight: 8 }]}>
            <View style={[styles.langItem, on && (night ? styles.langOnNight : styles.langOn)]}>
              <Txt v="smallSemi" color={night ? (on ? C.nightInk : C.nightMuted) : on ? C.text : C.textFaint}>
                {l.toUpperCase()}
              </Txt>
            </View>
          </Pressable>
        );
      })}
    </View>
  );
}

/** Page 1: User quote, two glowing emotion dots, and two models fading into the night. */
function FeelingStage() {
  const t = useT();
  return (
    <View style={StyleSheet.absoluteFill} pointerEvents="none">
      {/* Models behind the bottom heading; the fade into the night (45% to 61% of their height) is in the pictures */}
      <View
        style={[
          styles.modelWrap,
          { left: 6, top: 125, width: Math.round((590 * 277) / 852), height: 590 },
        ]}>
        <Image
          source={MODEL_WOMAN_1}
          style={StyleSheet.absoluteFill}
          contentFit="contain"
          contentPosition="top"
          accessibilityLabel={t.introAltWoman1}
        />
      </View>

      <View
        style={[
          styles.modelWrap,
          { right: 4, top: 111, width: Math.round((610 * 268) / 841), height: 610 },
        ]}>
        <Image
          source={MODEL_MAN_1}
          style={StyleSheet.absoluteFill}
          contentFit="contain"
          contentPosition="top"
          accessibilityLabel={t.introAltMan1}
        />
      </View>

      {/* Quote + emotion dots at top */}
      <View style={styles.quoteBlock}>
        <Txt style={styles.quote} color={INK} numberOfLines={2} maxFontSizeMultiplier={1.15}>
          {t.demoQuote}
          <Txt style={styles.cursor} color={AMBER}>
            |
          </Txt>
        </Txt>
        <View style={styles.emotions}>
          <View style={styles.emotionItem}>
            <View
              style={[
                styles.emotionDot,
                { backgroundColor: '#8B85FF', shadowColor: '#8B85FF' },
                Platform.OS === 'web' && ({ boxShadow: '0 0 12px #8B85FF' } as object),
              ]}
            />
            <Txt style={styles.emotionTxt} color={INK2} maxFontSizeMultiplier={1.2}>
              {t.emotion.confident}
            </Txt>
          </View>
          <View style={styles.emotionItem}>
            <View
              style={[
                styles.emotionDot,
                { backgroundColor: '#A59DC0', shadowColor: '#A59DC0' },
                Platform.OS === 'web' && ({ boxShadow: '0 0 12px #A59DC0' } as object),
              ]}
            />
            <Txt style={styles.emotionTxt} color={INK2} maxFontSizeMultiplier={1.2}>
              {t.emotion.anxious}
            </Txt>
          </View>
        </View>
      </View>
    </View>
  );
}

/** Page 2: 3x3 opaque wardrobe grid with 4 picked pieces and decorative Add tile. */
function WardrobeStage() {
  const t = useT();
  const cellW = (STAGE_W - 2 * GUTTER - 20) / 3;
  return (
    <View style={styles.wardrobeWrap} pointerEvents="none">
      <View style={styles.wardrobeHeader}>
        <Txt style={styles.wardrobeTitle} color={INK} maxFontSizeMultiplier={1.15}>
          {t.introWardrobeLabel}
        </Txt>
        <Txt style={styles.wardrobeCount} color={AMBER} maxFontSizeMultiplier={1.15}>
          {t.introWardrobePicked}
        </Txt>
      </View>
      <View style={styles.grid}>
        {WARDROBE_GRID.map((item) => (
          <View
            key={item.key}
            style={[
              styles.tile,
              { width: cellW },
              item.selected ? styles.tileOn : styles.tileOff,
            ]}>
            {item.selected && (
              <LinearGradient colors={[...TILE_ON_GRAD]} style={StyleSheet.absoluteFill} />
            )}
            <Image
              source={GARMENTS[item.key]}
              style={[styles.tileImg, !item.selected && styles.tileImgOff]}
              contentFit="contain"
              accessibilityElementsHidden
              importantForAccessibility="no"
            />
            {item.selected && (
              <View style={styles.badge}>
                <Feather name="check" size={12} color={ON_AMBER} />
              </View>
            )}
          </View>
        ))}
        <View style={[styles.tile, styles.tileAdd, { width: cellW }]}>
          <Feather name="plus" size={22} color={MUTED} />
          <Txt style={styles.addTxt} color={MUTED} maxFontSizeMultiplier={1.15}>
            {t.introWardrobeAdd}
          </Txt>
        </View>
      </View>
    </View>
  );
}

/** Page 3: 4 picked pieces on the left, full-body woman and man wearing them on the right. */
function TryOnStage() {
  const t = useT();
  return (
    <View style={StyleSheet.absoluteFill} pointerEvents="none">
      <View style={styles.miniCol}>
        {PICKED.map((key) => (
          <View key={key} style={styles.miniBox}>
            <LinearGradient colors={[...MINI_GRAD]} style={StyleSheet.absoluteFill} />
            <Image
              source={GARMENTS[key]}
              style={styles.miniImg}
              contentFit="contain"
              accessibilityElementsHidden
              importantForAccessibility="no"
            />
          </View>
        ))}
      </View>
      <View style={styles.tryModels}>
        <Image
          source={MODEL_WOMAN_2}
          style={{ width: Math.round((424 * 249) / 856), height: 424 }}
          contentFit="contain"
          contentPosition="bottom"
          accessibilityLabel={t.introAltWoman2}
        />
        <Image
          source={MODEL_MAN_2}
          style={{ width: Math.round((440 * 272) / 851), height: 440 }}
          contentFit="contain"
          contentPosition="bottom"
          accessibilityLabel={t.introAltMan2}
        />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: NIGHT_LOW },
  topShade: { position: 'absolute', left: 0, right: 0, top: 0 },
  scroller: { position: 'absolute', left: 0, right: 0 },
  topBar: {
    height: BAR,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: GUTTER,
    zIndex: 10,
  },
  brandWrap: {
    position: 'absolute',
    left: 0,
    right: 0,
    top: 0,
    bottom: 0,
    alignItems: 'center',
    justifyContent: 'center',
  },
  brand: {
    fontFamily: F.brand,
    fontSize: 20,
    lineHeight: 28,
    letterSpacing: 1.2,
  },
  introLang: { flexDirection: 'row', alignItems: 'center', marginLeft: -10 },
  introLangBtn: { width: 40, height: 44, alignItems: 'center', justifyContent: 'center' },
  introLangFirst: { alignItems: 'flex-start', paddingLeft: 10 },
  introLangInner: { alignItems: 'center' },
  introLangTxt: { fontFamily: F.body, fontSize: 14, lineHeight: 20 },
  introLangTxtOn: { fontFamily: F.bodyBold },
  introLangLine: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: -6,
    height: 2,
    borderRadius: 1,
    backgroundColor: AMBER,
  },
  loginBtn: { minWidth: 44, minHeight: 44, alignItems: 'flex-end', justifyContent: 'center' },
  loginSpacer: { width: 44, height: 44 },
  textBtnTxt: { fontFamily: F.bodyMed, fontSize: 15, lineHeight: 20 },

  // Fixed footer (spec bottom-to-top)
  footer: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    paddingHorizontal: GUTTER,
    zIndex: 10,
  },
  words: { minHeight: 112, justifyContent: 'flex-end', marginBottom: 6 },
  heading: {
    fontFamily: F.display,
    fontSize: 36,
    lineHeight: 44,
    letterSpacing: -1.26,
  },
  desc: {
    fontFamily: F.body,
    fontSize: 16,
    lineHeight: 24,
    marginTop: 8,
  },
  dotsRow: {
    height: 44,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'flex-start',
    marginBottom: 4,
  },
  dots: { flexDirection: 'row', marginLeft: -8 },
  dotHit: { paddingHorizontal: 8, height: 44, alignItems: 'center', justifyContent: 'center' },
  dot: { width: 8, height: 8, borderRadius: 4, backgroundColor: INACTIVE },
  dotOn: { width: 24, backgroundColor: AMBER },
  primaryBtn: {
    height: 50,
    borderRadius: 999,
    backgroundColor: AMBER,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 4,
  },
  primaryBtnTxt: { fontFamily: F.bodyBold, fontSize: 16, lineHeight: 24 },
  skipBtn: { height: 44, alignItems: 'center', justifyContent: 'center' },

  // Page 1 stage
  quoteBlock: { position: 'absolute', left: GUTTER, right: GUTTER, top: 13 },
  quote: { fontFamily: F.bodyMed, fontSize: 21, lineHeight: 29 },
  cursor: { fontFamily: F.body, fontSize: 21, lineHeight: 29 },
  emotions: { flexDirection: 'row', alignItems: 'center', gap: 20, marginTop: 12 },
  emotionItem: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  emotionDot: {
    width: 10,
    height: 10,
    borderRadius: 5,
    shadowOpacity: 0.9,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: 0 },
  },
  emotionTxt: { fontFamily: F.body, fontSize: 14, lineHeight: 20 },
  modelWrap: { position: 'absolute' },

  // Page 2 stage
  wardrobeWrap: { position: 'absolute', left: GUTTER, right: GUTTER, top: 19 },
  wardrobeHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 12,
  },
  wardrobeTitle: { fontFamily: F.bodyMed, fontSize: 14, lineHeight: 20 },
  wardrobeCount: { fontFamily: F.bodyMed, fontSize: 14, lineHeight: 20 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 },
  tile: {
    height: 118,
    borderRadius: 20,
    overflow: 'hidden',
    alignItems: 'center',
    justifyContent: 'center',
  },
  tileOn: { borderWidth: 1.5, borderColor: AMBER },
  tileOff: { backgroundColor: TILE_OFF_BG, borderWidth: 1, borderColor: TILE_OFF_BORDER },
  tileAdd: {
    backgroundColor: TILE_ADD_BG,
    borderWidth: 1.5,
    borderStyle: 'dashed',
    borderColor: INACTIVE,
    gap: 4,
  },
  tileImg: { width: 92, height: 92 },
  tileImgOff: { opacity: 0.42 },
  badge: {
    position: 'absolute',
    top: 8,
    right: 8,
    width: 20,
    height: 20,
    borderRadius: 10,
    backgroundColor: AMBER,
    alignItems: 'center',
    justifyContent: 'center',
  },
  addTxt: { fontFamily: F.body, fontSize: 13, lineHeight: 17 },

  // Page 3 stage
  miniCol: { position: 'absolute', left: GUTTER, top: 47, gap: 10 },
  miniBox: {
    width: 66,
    height: 66,
    borderRadius: 18,
    borderWidth: 1.5,
    borderColor: AMBER,
    overflow: 'hidden',
    alignItems: 'center',
    justifyContent: 'center',
  },
  miniImg: { width: 52, height: 52 },
  tryModels: {
    position: 'absolute',
    right: 12,
    top: 9,
    flexDirection: 'row',
    alignItems: 'flex-end',
    gap: 4,
  },
});

const useLangStyles = makeStyles((C) =>
  StyleSheet.create({
    lang: { flexDirection: 'row', backgroundColor: C.surface, borderRadius: R.chip, padding: 3 },
    langNight: { backgroundColor: C.nightTop, borderWidth: 1, borderColor: C.nightMuted },
    // 44px to touch around the small pill, which keeps its size
    langHit: { minHeight: 44, marginVertical: -10, justifyContent: 'center' },
    langItem: { paddingHorizontal: 10, paddingVertical: 5, borderRadius: R.chip },
    langOn: { backgroundColor: C.surfaceHigh },
    langOnNight: { backgroundColor: withAlpha(C.nightInk, 0.18) },
  }),
);
