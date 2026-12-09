import Feather from '@expo/vector-icons/Feather';
import * as Haptics from 'expo-haptics';
import { router } from 'expo-router';
import React from 'react';
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  useWindowDimensions,
  View,
  type StyleProp,
  type TextProps,
  type TextStyle,
  type ViewStyle,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { useT } from '@/lib/i18n';
import { MAX_SCALE, R, S, T, makeStyles, useColors } from '@/lib/theme';

export function tap() {
  if (Platform.OS !== 'web') Haptics.selectionAsync().catch(() => {});
}

type Variant = keyof typeof T;

// Web preview only: EXPO_PUBLIC_TEST_FONT_SCALE=1.5 imitates a larger phone text size (phones scale text natively).
const TEST_SCALE = Number(process.env.EXPO_PUBLIC_TEST_FONT_SCALE) || 1;
const scaled = (v: Variant) => {
  const k = Math.min(TEST_SCALE, MAX_SCALE[v]);
  return k === 1 ? null : { fontSize: T[v].fontSize * k, lineHeight: T[v].lineHeight * k };
};

/** The phone's text size setting (1 = default): screens use it to stack side-by-side columns when text is large. */
export function useTextScale() {
  return Math.max(useWindowDimensions().fontScale || 1, TEST_SCALE);
}

/** Text in one of the type scale's sizes. It grows with the phone's text size, up to MAX_SCALE for its size. */
export function Txt({
  v = 'body',
  color,
  style,
  ...rest
}: TextProps & { v?: Variant; color?: string; style?: StyleProp<TextStyle> }) {
  const C = useColors();
  return (
    <Text maxFontSizeMultiplier={MAX_SCALE[v]} {...rest} style={[T[v], scaled(v), { color: color ?? C.text }, style]} />
  );
}

export function Screen({
  children,
  scroll = true,
  contentStyle,
  edges = ['top'],
  footer,
  overlay,
}: {
  children: React.ReactNode;
  scroll?: boolean;
  contentStyle?: StyleProp<ViewStyle>;
  edges?: ('top' | 'bottom')[];
  /** Pinned under the scroll area and lifted above the keyboard (e.g. the main call to action). */
  footer?: React.ReactNode;
  /** Rendered above everything (e.g. a loading state). */
  overlay?: React.ReactNode;
}) {
  const C = useColors();
  const styles = useStyles();
  return (
    <SafeAreaView edges={edges} style={{ flex: 1, backgroundColor: C.bg }}>
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        {scroll ? (
          <ScrollView
            keyboardShouldPersistTaps="handled"
            contentContainerStyle={[styles.content, footer ? { paddingBottom: 24 } : null, contentStyle]}
            showsVerticalScrollIndicator={false}>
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

export function Button({
  label,
  onPress,
  loading,
  disabled,
  kind = 'primary',
  icon,
  style,
}: {
  label: string;
  onPress: () => void;
  loading?: boolean;
  disabled?: boolean;
  kind?: 'primary' | 'ghost';
  icon?: keyof typeof Feather.glyphMap;
  style?: StyleProp<ViewStyle>;
}) {
  const C = useColors();
  const styles = useStyles();
  const primary = kind === 'primary';
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: !!disabled, busy: !!loading }}
      disabled={disabled || loading}
      onPress={() => {
        tap();
        onPress();
      }}
      style={({ pressed }) => [
        styles.btn,
        primary ? styles.btnPrimary : styles.btnGhost,
        (disabled || loading) && { opacity: 0.45 },
        pressed && { transform: [{ scale: 0.98 }] },
        style,
      ]}>
      {loading ? (
        <ActivityIndicator color={primary ? C.onBrand : C.text} />
      ) : icon ? (
        <Feather name={icon} size={18} color={primary ? C.onBrand : C.text} />
      ) : null}
      <Txt v="bodySemi" color={primary ? C.onBrand : C.text}>
        {label}
      </Txt>
    </Pressable>
  );
}

export function Chip({
  label,
  selected,
  onPress,
  dot,
  plus,
}: {
  label: string;
  selected?: boolean;
  onPress: () => void;
  dot?: string;
  /** "+ Heyecanlı": adds something rather than selecting it */
  plus?: boolean;
}) {
  const C = useColors();
  const styles = useStyles();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ selected: !!selected }}
      onPress={() => {
        tap();
        onPress();
      }}
      style={({ pressed }) => [
        styles.chip,
        selected && styles.chipOn,
        pressed && { opacity: 0.8 },
      ]}>
      {plus && <Feather name="plus" size={15} color={C.text} />}
      {dot && <View style={[styles.dot, { backgroundColor: dot }]} />}
      <Txt v="smallSemi" color={selected ? C.onBrand : C.text}>
        {label}
      </Txt>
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
  const C = useColors();
  const styles = useStyles();
  return (
    <View style={styles.seg} accessibilityRole="tablist">
      {options.map((o) => {
        const on = o.key === value;
        return (
          <Pressable
            key={o.key}
            accessibilityRole="tab"
            accessibilityState={{ selected: on }}
            onPress={() => {
              tap();
              onChange(o.key);
            }}
            style={[styles.segItem, on && styles.segOn]}>
            <Txt v="smallSemi" color={on ? C.onBrand : C.text} numberOfLines={1}>
              {o.label}
            </Txt>
          </Pressable>
        );
      })}
    </View>
  );
}

export function IconButton({
  icon,
  onPress,
  label,
  color,
}: {
  icon: keyof typeof Feather.glyphMap;
  onPress: () => void;
  label: string;
  color?: string;
}) {
  const C = useColors();
  const styles = useStyles();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      hitSlop={8}
      onPress={() => {
        tap();
        onPress();
      }}
      style={({ pressed }) => [styles.iconBtn, pressed && { opacity: 0.7 }]}>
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
}: {
  title?: string;
  right?: React.ReactNode;
  onBack?: () => void;
  backIcon?: keyof typeof Feather.glyphMap;
}) {
  const C = useColors();
  const t = useT();
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', minHeight: 52, marginTop: S.xs, marginLeft: -10 }}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t.back}
        hitSlop={10}
        onPress={() => {
          tap();
          if (onBack) onBack();
          else if (router.canGoBack()) router.back();
          else router.replace('/');
        }}
        style={({ pressed }) => [{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }, pressed && { opacity: 0.6 }]}>
        <Feather name={backIcon} size={26} color={C.text} />
      </Pressable>
      <View style={{ flex: 1 }}>
        {title ? (
          <Txt v="bodySemi" numberOfLines={1}>
            {title}
          </Txt>
        ) : null}
      </View>
      {right ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>{right}</View> : null}
    </View>
  );
}

/** On/off switch that looks the same on iOS, Android and the web. */
export function Toggle({ value, onChange, label }: { value: boolean; onChange: (v: boolean) => void; label: string }) {
  const C = useColors();
  return (
    <Pressable
      accessibilityRole="switch"
      accessibilityState={{ checked: value }}
      accessibilityLabel={label}
      hitSlop={10}
      onPress={() => {
        tap();
        onChange(!value);
      }}
      style={{
        width: 52,
        height: 32,
        borderRadius: 16,
        padding: 3,
        backgroundColor: value ? C.brand : C.scheme === 'light' ? '#CFC9BF' : '#444444',
        justifyContent: 'center',
      }}>
      <View
        style={{
          width: 26,
          height: 26,
          borderRadius: 13,
          backgroundColor: value ? C.onBrand : '#FFFFFF',
          transform: [{ translateX: value ? 20 : 0 }],
          shadowColor: '#000',
          shadowOpacity: 0.2,
          shadowRadius: 2,
          shadowOffset: { width: 0, height: 1 },
          elevation: 2,
        }}
      />
    </Pressable>
  );
}

const useStyles = makeStyles((C) => StyleSheet.create({
  footer: {
    paddingHorizontal: S.gutter,
    paddingTop: 10,
    paddingBottom: 12,
    borderTopWidth: 1,
    borderTopColor: C.line,
    backgroundColor: C.bg,
    width: '100%',
    maxWidth: 640,
    alignSelf: 'center',
  },
  content: { paddingHorizontal: S.gutter, paddingBottom: 48, width: '100%', maxWidth: 640, alignSelf: 'center' },
  btn: {
    minHeight: 56,
    borderRadius: R.button,
    paddingHorizontal: 24,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 10,
  },
  btnPrimary: { backgroundColor: C.brand },
  btnGhost: { backgroundColor: 'transparent', borderWidth: 1, borderColor: C.line },
  chip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 7,
    paddingHorizontal: 14,
    minHeight: 40,
    borderRadius: R.chip,
    backgroundColor: C.surface,
    borderWidth: 1,
    borderColor: C.line,
  },
  chipOn: { borderColor: C.brand, backgroundColor: C.brand },
  dot: { width: 9, height: 9, borderRadius: 5 },
  seg: { flexDirection: 'row', borderRadius: 10, padding: 3, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface },
  segItem: { flex: 1, minHeight: 40, borderRadius: 8, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 8 },
  segOn: { backgroundColor: C.brand },
  iconBtn: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
  },
}));
