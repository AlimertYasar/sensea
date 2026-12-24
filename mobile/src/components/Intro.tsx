import { Image } from 'expo-image';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useRef, useState } from 'react';
import {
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
import { SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context';

import { EMOTION_COLOR } from '@/lib/catalog';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { LOOK_PHOTOS } from '@/lib/lookPhotos';
import type { Mood } from '@/lib/moodLight';
import { useStore } from '@/lib/store';
import { BUTTON_H, inkOn, R, S, makeStyles, useColors, withAlpha } from '@/lib/theme';
import type { EmotionKey } from '@/lib/types';
import { Garment } from './garments';
import { MoodLight } from './MoodLight';
import { ThemeSwitch } from './ThemeSwitch';
import { Tray } from './Tray';
import { Button, GlowDot, Panel, tap, Txt } from './ui';

// The first thing a new user sees: four pages to swipe through (feeling -> outfit, wardrobe, journal,
// style quiz).
// The night and its light stay still behind them; only the pages move.

const PAGES = 4;
const LATER = BUTTON_H + S.sm; // the second button of the last page
const BAR = 56; // language, theme and skip

const MIX: Mood[] = [
  { key: 'confident', share: 0.6 },
  { key: 'anxious', share: 0.4 },
];

export function Intro({
  page,
  onPage,
  onDone,
  onQuiz,
  onLogin,
}: {
  page: number;
  onPage: (n: number) => void;
  onDone: () => void;
  /** "Find my style now" on the last page */
  onQuiz: () => void;
  /** "I already have an account"; hidden when signed in */
  onLogin?: () => void;
}) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const still = useReducedMotion();
  const { height } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const [w, setW] = useState(0);
  const scroller = useRef<ScrollViewInstance>(null);
  // The words come first: the example takes the room they leave, so nothing has to be scrolled into view. Every page
  // gets the same size, from the longest words. Both are measured; until then these are close guesses.
  const [room, setRoom] = useState(height - insets.top - insets.bottom - BAR - 156);
  const [words, setWords] = useState<number[]>([]);
  const free = room - Math.max(150, ...words.filter(Boolean)) - S.lg;
  // room for the light between the top bar and the example, when there is any
  const sky = Math.max(S.sm, Math.min(64, Math.round(free * 0.16)));
  const artH = Math.max(170, Math.min(360, free - sky));
  // the night ends behind the example, so the text always sits on the page colour
  const lightH = insets.top + BAR + sky + artH;

  // Where the pages open. It must not follow `page`: on phones a changed contentOffset moves the scroll view at
  // once, so updating it halfway through a swipe pulls the page out from under the finger.
  const [start] = useState(page);
  // The web has no contentOffset, and a new width (rotation) moves the pages: go to the open page then.
  const open = useRef(page);
  useEffect(() => {
    if (w > 0) scroller.current?.scrollTo({ x: open.current * w, animated: false });
  }, [w]);

  // the light holds still while the pages move, so the swipe has the phone to itself
  const [moving, setMoving] = useState(false);
  const settle = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(
    () => () => {
      if (settle.current) clearTimeout(settle.current);
    },
    [],
  );

  // only scrolls: `page` follows from onScroll, for taps and swipes alike
  const go = (n: number) => scroller.current?.scrollTo({ x: n * w, animated: !still });
  const onScroll = (e: NativeSyntheticEvent<NativeScrollEvent>) => {
    // the web reports the end of a scroll a moment late: if the intro has closed by then, everything reads 0
    if (!e.nativeEvent.layoutMeasurement.width) return;
    const n = Math.max(0, Math.min(PAGES - 1, Math.round(e.nativeEvent.contentOffset.x / w)));
    open.current = n;
    if (n !== page) onPage(n);
    if (!moving) setMoving(true);
    if (settle.current) clearTimeout(settle.current);
    settle.current = setTimeout(() => setMoving(false), 160);
  };

  const pages = [
    { title: t.obTitle1, body: t.obBody1, art: <FeelingArt height={artH} /> },
    { title: t.introWardrobeTitle, body: t.introWardrobeBody, note: t.plus, art: <WardrobeArt height={artH} /> },
    { title: t.introJournalTitle, body: t.introJournalBody, art: <JournalArt height={artH} /> },
    { title: t.introStyleTitle, body: t.introStyleBody, note: t.introStyleNote, art: <StyleArt height={artH - LATER} /> },
  ];
  const last = page === PAGES - 1;
  const extra = last ? LATER : 0; // the footer is taller there

  return (
    <View style={{ flex: 1, backgroundColor: C.paper }}>
      <StatusBar style="light" />
      <MoodLight moods={MIX} seed={11} horizon={0.32} height={lightH} fadeTo={C.paper} paused={moving} style={[styles.light, { height: lightH }]} />
      <SafeAreaView edges={['top', 'bottom']} style={{ flex: 1 }}>
        <View style={styles.top}>
          <View style={styles.switches}>
            <LanguageSwitch night />
            <ThemeSwitch night />
          </View>
          {!last && (
            <Pressable
              accessibilityRole="button"
              onPress={() => {
                tap();
                onDone();
              }}
              style={({ pressed }) => [styles.skip, pressed && { opacity: 0.6 }]}>
              <Txt v="bodySemi" color={C.nightInk}>
                {t.introSkip}
              </Txt>
            </Pressable>
          )}
        </View>

        <View style={{ flex: 1 }} onLayout={(e) => {
            setW(e.nativeEvent.layout.width);
            setRoom(Math.round(e.nativeEvent.layout.height + extra));
          }}>
          {w > 0 && (
            <ScrollView
              ref={scroller}
              horizontal
              pagingEnabled
              contentOffset={{ x: start * w, y: 0 }}
              showsHorizontalScrollIndicator={false}
              scrollEventThrottle={16}
              onScroll={onScroll}>
              {pages.map((p, i) => (
                <View
                  key={i}
                  style={{ width: w }}
                  aria-hidden={i !== page}
                  accessibilityElementsHidden={i !== page}
                  importantForAccessibility={i === page ? 'auto' : 'no-hide-descendants'}>
                  <ScrollView showsVerticalScrollIndicator={false} contentContainerStyle={[styles.page, { paddingTop: sky }]}>
                    {p.art}
                    <View
                      onLayout={(e) => {
                        const h = Math.ceil(e.nativeEvent.layout.height);
                        setWords((all) => (all[i] === h ? all : pages.map((_, n) => (n === i ? h : (all[n] ?? 0)))));
                      }}
                      style={{ paddingTop: S.xl }}>
                      <Txt v="display" accessibilityRole="header">
                        {p.title}
                      </Txt>
                      <Txt v="body" color={C.muted} style={{ marginTop: S.md }}>
                        {p.body}
                      </Txt>
                      {p.note && (
                        <Txt v="smallSemi" color={C.accent} style={{ marginTop: S.sm }}>
                          {p.note}
                        </Txt>
                      )}
                    </View>
                  </ScrollView>
                </View>
              ))}
            </ScrollView>
          )}
        </View>

        <View style={styles.footer}>
          <View style={styles.dots}>
            {pages.map((_, i) => (
              <Pressable
                key={i}
                accessibilityRole="button"
                accessibilityLabel={fmt(t.introPage, { n: i + 1 })}
                accessibilityState={{ selected: i === page }}
                aria-current={i === page}
                onPress={() => go(i)}
                style={styles.dotHit}>
                <View style={[styles.dot, i === page && styles.dotOn]} />
              </Pressable>
            ))}
          </View>
          <Button label={last ? t.introStyleGo : t.next} onPress={() => (last ? onQuiz() : go(page + 1))} />
          {last && <Button label={t.introStyleLater} kind="ghost" onPress={onDone} style={{ marginTop: S.sm }} />}
          {onLogin && (
            <Pressable accessibilityRole="button" onPress={onLogin} style={styles.login}>
              <Txt v="smallSemi" color={C.accent}>
                {t.haveAccount}
              </Txt>
            </Pressable>
          )}
        </View>
      </SafeAreaView>
    </View>
  );
}

/** TR / EN, on the page or on the night. */
export function LanguageSwitch({ night }: { night?: boolean }) {
  const C = useColors();
  const styles = useStyles();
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
            hitSlop={8}
            onPress={() => setProfile({ locale: l })}
            style={[styles.langItem, on && (night ? styles.langOnNight : styles.langOn)]}>
            <Txt v="smallSemi" color={night ? (on ? C.nightInk : C.nightMuted) : on ? C.text : C.textFaint}>
              {l.toUpperCase()}
            </Txt>
          </Pressable>
        );
      })}
    </View>
  );
}

const OUTFIT = [
  { type: 'blazer', color: '#2B3352' },
  { type: 'shirt', color: '#EFEAE0' },
  { type: 'trousers', color: '#B5AEA4' },
  { type: 'loafers', color: '#4A2C20' },
];

/** What you write, the feelings it holds, and the outfit they turn into. */
function FeelingArt({ height }: { height: number }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const cell = Math.min(110, (height - 118) / 2);
  return (
    <Panel padded={false} style={[styles.art, { height }]}>
      <View style={{ padding: S.lg, gap: S.sm }}>
        <Txt v="lead" numberOfLines={2} maxFontSizeMultiplier={1.15}>
          {t.demoQuote}
        </Txt>
        <View style={styles.mix}>
          {MIX.map((m) => (
            <View key={m.key} style={styles.mixItem}>
              <GlowDot color={EMOTION_COLOR[m.key as EmotionKey]} size={10} />
              <Txt v="tiny" color={C.muted} maxFontSizeMultiplier={1.2}>
                {t.emotion[m.key as EmotionKey]}
              </Txt>
            </View>
          ))}
        </View>
      </View>
      <Tray style={styles.tray}>
        {OUTFIT.map((p) => (
          <View key={p.type} style={styles.half}>
            <Garment type={p.type} color={p.color} size={cell} tight />
          </View>
        ))}
      </Tray>
    </Panel>
  );
}

// what both models wear in the photos below
const CLOSET = [
  { type: 'coat', color: '#BE9462' },
  { type: 'knit', color: '#EFE6D6' },
  { type: 'trousers', color: '#EDE6D8' },
  { type: 'loafers', color: '#4A2C20' },
];

/** One outfit on two people, and the pieces of the wardrobe it is made of. */
function WardrobeArt({ height }: { height: number }) {
  const styles = useStyles();
  const strip = Math.min(92, Math.round(height * 0.26));
  return (
    <Panel padded={false} style={[styles.art, { height }]}>
      <View style={{ flexDirection: 'row', height: height - strip }}>
        {['w-old-knit', 'm-old-knit'].map((k) => (
          <Image key={k} source={LOOK_PHOTOS[k]} style={{ flex: 1, height: '100%' }} contentFit="cover" contentPosition="top" />
        ))}
      </View>
      <Tray style={[styles.strip, { height: strip }]}>
        {CLOSET.map((p) => (
          <Garment key={p.type} type={p.type} color={p.color} size={Math.round(strip * 0.72)} tight />
        ))}
      </Tray>
    </Panel>
  );
}

// a sample month: the feeling of each day, '' = nothing written
const MONTH = (
  'calm,happy,,excited,tired,happy,calm,,anxious,sad,calm,happy,excited,happy,confident,,tired,calm,calm,happy,' +
  'excited,angry,,calm,happy,confident,happy,,calm,excited,'
).split(',') as (EmotionKey | '')[];

/** A month of the journal's calendar, each day in the colour of its feeling. */
function JournalArt({ height }: { height: number }) {
  const C = useColors();
  const styles = useStyles();
  const size = Math.min(40, (height - 2 * S.lg - 4 * 8) / 5);
  return (
    <Panel padded={false} style={[styles.art, styles.month, { height }]}>
      {[0, 1, 2, 3, 4].map((week) => (
        <View key={week} style={styles.week}>
          {Array.from({ length: 7 }, (_, i) => {
            const n = week * 7 + i;
            if (n >= MONTH.length) return <View key={i} style={{ width: size, height: size }} />;
            const k = MONTH[n];
            const color = k ? EMOTION_COLOR[k] : null;
            return (
              <View
                key={i}
                style={[
                  styles.day,
                  { width: size, height: size, borderRadius: size / 2 },
                  color && { backgroundColor: color, shadowColor: color, shadowOpacity: 0.45, shadowRadius: 8, shadowOffset: { width: 0, height: 0 } },
                ]}>
                <Txt v="small" color={color ? inkOn(color) : C.muted} maxFontSizeMultiplier={1.1}>
                  {n + 1}
                </Txt>
              </View>
            );
          })}
        </View>
      ))}
    </Panel>
  );
}

const LOOKS = ['w-casual-cardigan', 'm-street-hoodie', 'w-old-knit'];

/** Three outfits of the style quiz, side by side; lower than the others, for the second button under it. */
function StyleArt({ height }: { height: number }) {
  const styles = useStyles();
  return (
    <Panel padded={false} style={[styles.art, { height, flexDirection: 'row' }]}>
      {LOOKS.map((k) => (
        <Image key={k} source={LOOK_PHOTOS[k]} style={{ flex: 1, height: '100%' }} contentFit="cover" />
      ))}
    </Panel>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    light: { position: 'absolute', left: 0, right: 0, top: 0 },
    top: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', minHeight: BAR, paddingHorizontal: S.gutter },
    switches: { flexDirection: 'row', alignItems: 'center', gap: S.sm },
    skip: { minWidth: 44, minHeight: 44, alignItems: 'flex-end', justifyContent: 'center' },
    page: { paddingHorizontal: S.gutter, paddingBottom: S.lg, width: '100%', maxWidth: 640, alignSelf: 'center' },
    footer: { paddingHorizontal: S.gutter, paddingBottom: S.sm, width: '100%', maxWidth: 640, alignSelf: 'center' },
    dots: { flexDirection: 'row', marginLeft: -8, marginBottom: S.xs },
    dotHit: { paddingHorizontal: 8, height: 44, alignItems: 'center', justifyContent: 'center' },
    dot: { width: 8, height: 8, borderRadius: 4, backgroundColor: C.rule },
    dotOn: { width: 24, backgroundColor: C.accent },
    login: { alignSelf: 'center', minHeight: 44, justifyContent: 'center', paddingHorizontal: S.md },
    lang: { flexDirection: 'row', backgroundColor: C.surface, borderRadius: R.chip, padding: 3 },
    langNight: { backgroundColor: C.nightTop, borderWidth: 1, borderColor: C.nightMuted },
    langItem: { paddingHorizontal: 10, paddingVertical: 5, borderRadius: R.chip },
    langOn: { backgroundColor: C.surfaceHigh },
    langOnNight: { backgroundColor: withAlpha(C.nightInk, 0.18) },
    art: { overflow: 'hidden' },
    mix: { flexDirection: 'row', gap: S.lg },
    mixItem: { flexDirection: 'row', alignItems: 'center', gap: 8 },
    tray: { flex: 1, flexDirection: 'row', flexWrap: 'wrap', alignContent: 'space-evenly' },
    strip: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-evenly' },
    half: { width: '50%', alignItems: 'center' },
    month: { padding: S.lg, justifyContent: 'space-between' },
    week: { flexDirection: 'row', justifyContent: 'space-between' },
    day: { alignItems: 'center', justifyContent: 'center' },
  }),
);
