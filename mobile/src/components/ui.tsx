import Feather from '@expo/vector-icons/Feather';
import * as Haptics from 'expo-haptics';
import { LinearGradient } from 'expo-linear-gradient';
import { useIsFocused, useScrollToTop } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import React, { useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Keyboard,
  KeyboardAvoidingView,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  useWindowDimensions,
  View,
  type ScrollViewInstance,
  type StyleProp,
  type TextProps,
  type TextStyle,
  type ViewStyle,
} from 'react-native';
import Animated, { interpolateColor, useAnimatedStyle, useReducedMotion, useSharedValue, withTiming } from 'react-native-reanimated';
import { SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Path } from 'react-native-svg';

import { useT } from '@/lib/i18n';
import { goBack } from '@/lib/openTab';
import { useKeyboardReveal } from '@/lib/useKeyboardReveal';
import { BUTTON_H, MAX_SCALE, R, S, T, lit, makeStyles, rimOf, useColors, withAlpha, type Palette } from '@/lib/theme';

export function tap() {
  if (Platform.OS !== 'web') Haptics.selectionAsync().catch(() => {});
}

type Variant = keyof typeof T;

// Web preview only: EXPO_PUBLIC_TEST_FONT_SCALE=1.5 imitates a larger phone text size (phones scale text natively).
const TEST_SCALE = Number(process.env.EXPO_PUBLIC_TEST_FONT_SCALE) || 1;
const scaled = (v: Variant, max?: number | null) => {
  const k = Math.min(TEST_SCALE, max || MAX_SCALE[v]);
  return k === 1 ? null : { fontSize: T[v].fontSize * k, lineHeight: T[v].lineHeight * k };
};

/** The phone's text size setting (1 = default): screens use it to stack side-by-side columns when text is large. */
export function useTextScale() {
  return Math.max(useWindowDimensions().fontScale || 1, TEST_SCALE);
}

/** The phone's text is clearly enlarged: side-by-side buttons are stacked and cut labels get a second line. */
export const useLargeText = () => useTextScale() > 1.15;

/** Short names in narrow tiles and segments grow less than other text, so a word never breaks in the middle. */
export const TILE_SCALE = 1.2;
export const SEG_SCALE = 1.35;

/** Text in one of the type scale's sizes. It grows with the phone's text size, up to MAX_SCALE for its size. */
export function Txt({
  v = 'body',
  color,
  style,
  ...rest
}: TextProps & { v?: Variant; color?: string; style?: StyleProp<TextStyle> }) {
  const C = useColors();
  return (
    <Text maxFontSizeMultiplier={MAX_SCALE[v]} {...rest} style={[T[v], scaled(v, rest.maxFontSizeMultiplier), { color: color ?? C.text }, style]} />
  );
}

export function Screen({
  children,
  scroll = true,
  contentStyle,
  edges = ['top'],
  footer,
  overlay,
  sheet,
  nightHeight,
  fieldRoom,
}: {
  children: React.ReactNode;
  scroll?: boolean;
  contentStyle?: StyleProp<ViewStyle>;
  edges?: ('top' | 'bottom')[];
  /** Pinned under the scroll area and lifted above the keyboard (e.g. the main call to action). */
  footer?: React.ReactNode;
  /** Rendered above everything (e.g. a loading state). */
  overlay?: React.ReactNode;
  /** Opened as a card that starts below the top of the phone (iOS "modal" screens): the keyboard covers more of it. */
  sheet?: boolean;
  /** The page starts with a night this tall: the clock over it is light until it is scrolled away. */
  nightHeight?: number;
  /** How much under the field being typed in should stay in view above the keyboard. */
  fieldRoom?: number;
}) {
  const C = useColors();
  const styles = useStyles();
  const scroller = useRef<ScrollViewInstance>(null);
  useScrollToTop(scroller); // tapping the open tab again
  const reveal = useKeyboardReveal(scroller, fieldRoom);
  const window = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const [height, setHeight] = useState(0);
  const [pastNight, setPastNight] = useState(false);
  return (
    <SafeAreaView
      edges={edges}
      onLayout={sheet ? (e) => setHeight(e.nativeEvent.layout.height) : undefined}
      style={{ flex: 1, backgroundColor: C.bg }}>
      {!!nightHeight && !pastNight && <NightStatusBar />}
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        keyboardVerticalOffset={sheet && height ? Math.max(0, window.height - height) : 0}>
        {scroll ? (
          <ScrollView
            ref={scroller}
            keyboardShouldPersistTaps="handled"
            contentContainerStyle={[styles.content, footer ? { paddingBottom: 24 } : null, contentStyle]}
            showsVerticalScrollIndicator={false}
            {...reveal}
            scrollEventThrottle={16}
            onScroll={(e) => {
              reveal?.onScroll(e);
              if (nightHeight) setPastNight(e.nativeEvent.contentOffset.y > nightHeight - insets.top);
            }}>
            {children}
          </ScrollView>
        ) : (
          <View style={[styles.content, { flex: 1 }, contentStyle]}>{children}</View>
        )}
        {footer && <View style={styles.footer}>{footer}</View>}
      </KeyboardAvoidingView>
      {overlay}
    </SafeAreaView>
  );
}

/**
 * A light clock and battery over a night. Only while its screen is the open one: tabs and the pages under the open one
 * stay mounted, and would leave the light text on their neighbours' light pages.
 */
export function NightStatusBar() {
  return useIsFocused() ? <StatusBar style="light" /> : null;
}

export function Button({
  label,
  onPress,
  loading,
  disabled,
  kind = 'primary',
  danger,
  icon,
  small,
  style,
  testID,
}: {
  label: string;
  onPress: () => void;
  loading?: boolean;
  disabled?: boolean;
  /** primary: the one main action (flat ink by day, amber at night); ghost: a quiet outlined pill */
  kind?: 'primary' | 'ghost';
  /** a ghost button that deletes: its icon and label are red */
  danger?: boolean;
  icon?: keyof typeof Feather.glyphMap;
  /** 36px pill (e.g. "Değiştir") */
  small?: boolean;
  style?: StyleProp<ViewStyle>;
  testID?: string;
}) {
  const C = useColors();
  const styles = useStyles();
  const primary = kind === 'primary';
  const off = primary && !!disabled && !loading && C.scheme === 'light'; // half-faded ink reads as dirty grey on paper
  const fg = off ? C.muted : primary ? C.actionInk : danger ? C.danger : C.ink;
  const large = useLargeText();
  return (
    <Pressable
      testID={testID}
      accessibilityRole="button"
      accessibilityState={{ disabled: !!disabled, busy: !!loading }}
      disabled={disabled || loading}
      onPress={() => {
        tap();
        onPress();
      }}
      style={({ pressed }) => [
        styles.btn,
        small && styles.btnSmall,
        primary ? styles.btnPrimary : styles.btnGhost,
        off ? styles.btnOff : (disabled || loading) && { opacity: 0.55 },
        pressed && { transform: [{ translateY: 1 }] },
        large && { paddingVertical: 6 },
        style,
      ]}>
      {loading ? (
        <ActivityIndicator color={fg} />
      ) : icon ? (
        <Feather name={icon} size={small ? 15 : 18} color={fg} />
      ) : null}
      <Txt v={small ? 'smallSemi' : 'bodySemi'} color={fg} numberOfLines={large ? 2 : 1} style={large && styles.btnLabel}>
        {label}
      </Txt>
    </Pressable>
  );
}

/** The paper2 -> paper3 gradient that makes a surface look lit from above (fills its parent). */
function Lit({ C, radius }: { C: Palette; radius: number }) {
  return (
    <LinearGradient
      pointerEvents="none"
      colors={[C.paper2, C.paper3]}
      style={[StyleSheet.absoluteFill, { borderRadius: radius, zIndex: -1 }]}
    />
  );
}

/** A panel lit from above: radius 20, paper gradient, a hairline of light on top and a soft shadow. */
export function Panel({
  children,
  style,
  padded = true,
}: {
  children: React.ReactNode;
  style?: StyleProp<ViewStyle>;
  padded?: boolean;
}) {
  const C = useColors();
  const styles = useStyles();
  return (
    <View style={[styles.panel, padded && { padding: S.lg }, style]}>
      <Lit C={C} radius={R.panel} />
      {children}
    </View>
  );
}

/** A small round light in a feeling's colour, glowing a little. */
export function GlowDot({ color, size = 14 }: { color: string; size?: number }) {
  return (
    <View
      style={{
        width: size,
        height: size,
        borderRadius: size / 2,
        backgroundColor: color,
        shadowColor: color,
        shadowOpacity: 0.75,
        shadowRadius: size * 0.7,
        shadowOffset: { width: 0, height: 0 },
      }}
    />
  );
}

interface SheetProps {
  onClose: () => void;
  title: string;
  children: React.ReactNode;
}

/** A bottom sheet (dimmed backdrop, rounded top). Tap outside or the system back to close. */
export function Sheet({ visible, ...rest }: SheetProps & { visible: boolean }) {
  useEffect(() => {
    if (visible) Keyboard.dismiss(); // a field on the page below would keep the keyboard over the sheet
  }, [visible]);
  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={rest.onClose} aria-label={rest.title}>
      <SheetCard {...rest} />
    </Modal>
  );
}

/** The dimmed part around a sheet: a tap closes it. Screen readers and the keyboard use the sheet's own close button. */
export function Backdrop({ onPress }: { onPress: () => void }) {
  return (
    <Pressable
      style={StyleSheet.absoluteFill}
      onPress={onPress}
      accessible={false}
      aria-hidden
      tabIndex={-1}
      importantForAccessibility="no"
    />
  );
}

/** What a sheet looks like; on its own on a see-through page (app/permission.tsx). */
export function SheetCard({ onClose, title, children, page }: SheetProps & { page?: boolean }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  return (
    <View style={[styles.sheetBack, { backgroundColor: C.scrim }]} {...(page && { role: 'dialog' as const, 'aria-modal': true, 'aria-label': title })}>
      <Backdrop onPress={onClose} />
      <SafeAreaView edges={['bottom']} style={styles.sheet} accessibilityViewIsModal>
        <View style={styles.sheetGrip} />
        <View style={styles.sheetHead}>
          <Txt v="h2" style={{ flex: 1 }} accessibilityRole="header">
            {title}
          </Txt>
          <IconButton icon="x" label={t.close} onPress={onClose} />
        </View>
        {children}
      </SafeAreaView>
    </View>
  );
}

export function Chip({
  label,
  selected,
  onPress,
  dot,
  swatch,
  plus,
  more,
  testID,
}: {
  label: string;
  selected?: boolean;
  onPress: () => void;
  /** a feeling's colour: drawn as a small glowing light */
  dot?: string;
  /** a plain colour sample (outlined when it would melt into the page) */
  swatch?: string;
  /** "+ Heyecanlı": adds something rather than selecting it */
  plus?: boolean;
  /** opens a list of choices: a small arrow at the end */
  more?: boolean;
  testID?: string;
}) {
  const C = useColors();
  const styles = useStyles();
  return (
    <Pressable
      testID={testID}
      accessibilityRole="button"
      accessibilityState={{ selected: !!selected }}
      aria-pressed={!!selected}
      hitSlop={{ top: 2, bottom: 2 }}
      accessibilityLabel={more ? label : undefined} // without the arrow's glyph
      onPress={() => {
        tap();
        onPress();
      }}
      style={({ pressed }) => [styles.chip, (dot || swatch) && styles.chipDot, selected && styles.chipOn, pressed && { transform: [{ translateY: 1 }] }]}>
      {plus && !dot && <Feather name="plus" size={15} color={C.ink} />}
      {dot && <GlowDot color={dot} />}
      {swatch && <View style={[styles.swatch, { backgroundColor: swatch }, rimOf(C, swatch)]} />}
      <Txt v="smallSemi" color={C.ink}>
        {label}
      </Txt>
      {more && <Feather name="chevron-down" size={15} color={C.muted} />}
    </Pressable>
  );
}

export function Segmented<K extends string>({
  options,
  value,
  onChange,
}: {
  options: { key: K; label: string }[];
  value: K;
  onChange: (k: K) => void;
}) {
  const styles = useStyles();
  return (
    <View style={styles.seg} accessibilityRole="tablist">
      {options.map((o) => {
        const on = o.key === value;
        return (
          <SegmentItem key={o.key} on={on} label={o.label} onPress={() => onChange(o.key)} role="tab" style={styles.segItem} />
        );
      })}
    </View>
  );
}

/**
 * One option of a segmented control. The chosen one is a flat cap (`segOn`).
 * `children` replace the label (icon + text).
 */
export function SegmentItem({
  on,
  label,
  onPress,
  role = 'tab',
  style,
  children,
  accessibilityLabel,
  testID,
}: {
  on: boolean;
  label: string;
  onPress: () => void;
  role?: 'tab' | 'radio';
  style?: StyleProp<ViewStyle>;
  children?: React.ReactNode;
  accessibilityLabel?: string;
  testID?: string;
}) {
  const C = useColors();
  const styles = useStyles();
  const large = useLargeText();
  return (
    <Pressable
      testID={testID}
      accessibilityRole={role}
      hitSlop={{ top: 4, bottom: 4 }}
      accessibilityState={role === 'tab' ? { selected: on } : { checked: on }}
      {...(role === 'tab' ? { 'aria-selected': on } : { 'aria-checked': on })}
      accessibilityLabel={accessibilityLabel}
      onPress={() => {
        tap();
        onPress();
      }}
      style={({ pressed }) => [styles.segItem, on && styles.segOn, style, pressed && !on && { opacity: 0.7 }]}>
      {children ?? (
        <Txt v="smallSemi" color={on ? C.segInk : C.muted} numberOfLines={large ? 2 : 1} maxFontSizeMultiplier={SEG_SCALE} style={large && styles.segLabel}>
          {label}
        </Txt>
      )}
    </Pressable>
  );
}

export function IconButton({
  icon,
  onPress,
  label,
  color,
  disabled,
}: {
  icon: keyof typeof Feather.glyphMap;
  onPress: () => void;
  label: string;
  color?: string;
  disabled?: boolean;
}) {
  const C = useColors();
  const styles = useStyles();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={disabled ? { disabled } : undefined}
      disabled={disabled}
      hitSlop={8}
      onPress={() => {
        tap();
        onPress();
      }}
      style={({ pressed }) => [styles.iconBtn, disabled && { opacity: 0.35 }, pressed && { opacity: 0.7 }]}>
      <Feather name={icon} size={22} color={color ?? C.text} />
    </Pressable>
  );
}

/** Back chevron + optional title and right-side actions, for screens opened from Bugün. */
export function TopBar({
  title,
  right,
  onBack,
  backIcon = 'chevron-left',
  tint,
  style,
}: {
  title?: string;
  right?: React.ReactNode;
  onBack?: () => void;
  backIcon?: keyof typeof Feather.glyphMap;
  /** icon and title colour (nightInk on the night) */
  tint?: string;
  style?: StyleProp<ViewStyle>;
}) {
  const C = useColors();
  const t = useT();
  const ink = tint ?? C.text;
  return (
    <View style={[{ flexDirection: 'row', alignItems: 'center', minHeight: 56, marginTop: S.xs, marginLeft: -10 }, style]}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t.back}
        hitSlop={10}
        onPress={() => {
          tap();
          if (onBack) onBack();
          else goBack();
        }}
        style={({ pressed }) => [{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }, pressed && { opacity: 0.6 }]}>
        <Feather name={backIcon} size={24} color={ink} />
      </Pressable>
      <View style={{ flex: 1 }}>
        {title ? (
          <Txt v="bodySemi" numberOfLines={1} color={ink}>
            {title}
          </Txt>
        ) : null}
      </View>
      {right ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>{right}</View> : null}
    </View>
  );
}

/**
 * On/off switch that looks the same on iOS, Android and the web. On: filled, with a tick; off: an empty outline with a
 * small knob, so the two differ by shape too and no word is needed beside it.
 */
export function Toggle({ value, onChange, label }: { value: boolean; onChange: (v: boolean) => void; label: string }) {
  const C = useColors();
  const reduced = useReducedMotion();
  const on = useSharedValue(value ? 1 : 0);
  useEffect(() => {
    const to = value ? 1 : 0;
    on.set(reduced ? to : withTiming(to, { duration: 180 }));
  }, [value, reduced, on]);
  const empty = withAlpha(C.accent, 0); // out here: a plain function called on the UI thread closes the app
  const track = useAnimatedStyle(() => ({
    backgroundColor: interpolateColor(on.value, [0, 1], [empty, C.accent]),
    borderColor: interpolateColor(on.value, [0, 1], [C.muted, C.accent]),
  }));
  const knob = useAnimatedStyle(() => ({
    backgroundColor: interpolateColor(on.value, [0, 1], [C.muted, C.accentInk]),
    transform: [{ translateX: on.value * 20 }, { scale: 0.62 + on.value * 0.38 }],
  }));
  const tick = useAnimatedStyle(() => ({ opacity: on.value }));
  return (
    <Pressable
      accessibilityRole="switch"
      accessibilityState={{ checked: value }}
      aria-checked={value}
      accessibilityLabel={label}
      hitSlop={{ left: 8, right: 8 }}
      onPress={() => {
        tap();
        onChange(!value);
      }}
      style={toggle.touch}>
      <Animated.View style={[toggle.track, track]}>
        <Animated.View style={[toggle.knob, knob]}>
          <Animated.View style={tick}>
            <Svg width={14} height={14} viewBox="0 0 24 24" fill="none">
              <Path d="M20 6L9 17l-5-5" stroke={C.accent} strokeWidth={3.5} strokeLinecap="round" strokeLinejoin="round" />
            </Svg>
          </Animated.View>
        </Animated.View>
      </Animated.View>
    </Pressable>
  );
}

const toggle = StyleSheet.create({
  touch: { width: 52, height: 44, marginVertical: -6, justifyContent: 'center' }, // 44px to the finger, 32px in the row
  track: { width: 52, height: 32, borderRadius: 16, borderWidth: 2 },
  knob: { position: 'absolute', top: 1, left: 1, width: 26, height: 26, borderRadius: 13, alignItems: 'center', justifyContent: 'center' },
});

const useStyles = makeStyles((C) => StyleSheet.create({
  footer: {
    paddingHorizontal: S.gutter,
    paddingTop: 12,
    paddingBottom: 12,
    backgroundColor: C.bg,
    width: '100%',
    maxWidth: 640,
    alignSelf: 'center',
  },
  content: { paddingHorizontal: S.gutter, paddingBottom: 48, width: '100%', maxWidth: 640, alignSelf: 'center' },
  btn: {
    zIndex: 0,
    minHeight: BUTTON_H,
    borderRadius: R.pill,
    paddingHorizontal: 24,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
  },
  btnLabel: { flexShrink: 1, textAlign: 'center' },
  btnSmall: { minHeight: 36, paddingHorizontal: 16, gap: 6 },
  btnPrimary: { backgroundColor: C.action },
  btnOff: { backgroundColor: C.paper3 },
  btnGhost: { borderWidth: 1, borderColor: C.outline },
  panel: { zIndex: 0, borderRadius: R.panel, ...lit(C) },
  chip: {
    zIndex: 0,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    paddingHorizontal: 16,
    minHeight: 40,
    borderRadius: R.pill,
    borderWidth: 1,
    borderColor: C.rule,
  },
  chipDot: { paddingLeft: 12 },
  swatch: { width: 16, height: 16, borderRadius: 8 },
  chipOn: { borderColor: C.accent, backgroundColor: C.accentSoft },
  seg: { flexDirection: 'row', borderRadius: R.pill, padding: 3, gap: 2, borderWidth: 1, borderColor: C.rule },
  segItem: { flex: 1, minHeight: 36, borderRadius: R.pill, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 8 },
  segLabel: { textAlign: 'center' },
  segOn: { backgroundColor: C.segOn },
  sheetBack: { flex: 1, justifyContent: 'flex-end', alignItems: 'center' },
  sheet: {
    width: '100%',
    maxWidth: 560,
    maxHeight: '88%',
    backgroundColor: C.paper,
    borderTopLeftRadius: R.panel + 4,
    borderTopRightRadius: R.panel + 4,
    paddingHorizontal: S.gutter,
    paddingBottom: S.lg,
    ...lit(C),
  },
  sheetGrip: { alignSelf: 'center', width: 40, height: 4, borderRadius: 2, backgroundColor: C.rule, marginTop: 10 },
  sheetHead: { flexDirection: 'row', alignItems: 'center', minHeight: 52, marginTop: S.xs, marginBottom: S.sm },
  iconBtn: {
    width: 44,
    height: 44,
    borderRadius: 22,
    alignItems: 'center',
    justifyContent: 'center',
  },
}));
