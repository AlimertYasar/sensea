import type { BottomTabBarProps } from 'expo-router/js-tabs';
import { useEffect, useState } from 'react';
import { Keyboard, Platform, Pressable, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useT } from '@/lib/i18n';
import { S, makeStyles, useColors } from '@/lib/theme';
import { LogoMark } from './LogoMark';
import { tap, Txt } from './ui';

const ITEM_H = 48;
const padBottom = (inset: number) => Math.max(inset - 6, S.xs);
/** How tall the menu is on a phone with this bottom inset (line + padding + items). */
export const menuHeight = (inset: number) => 1 + S.xs + ITEM_H + padBottom(inset);

/**
 * The bottom menu: words on both sides of the logo. The logo is Bugün (the home screen): in its own colours while
 * it is open, in plain ink otherwise. An open word is underlined.
 */
export function TabBar({ state, descriptors, emitter, navigateToTab }: BottomTabBarProps) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const insets = useSafeAreaInsets();
  // Android resizes the window for the keyboard, which would lift the menu above it
  const [typing, setTyping] = useState(false);
  useEffect(() => {
    if (Platform.OS !== 'android') return;
    const subs = [
      Keyboard.addListener('keyboardDidShow', () => setTyping(true)),
      Keyboard.addListener('keyboardDidHide', () => setTyping(false)),
    ];
    return () => subs.forEach((s) => s.remove());
  }, []);

  const current = state.routes[state.index];
  const hidden = StyleSheet.flatten(descriptors[current.key].options.tabBarStyle)?.display === 'none';
  if (typing || hidden) return null;

  const tab = (name: string) => {
    const route = state.routes.find((r) => r.name === name);
    if (!route) return { on: false, press: () => {} };
    const on = route.key === current.key;
    return {
      on,
      press: () => {
        tap();
        const e = emitter.emit({ type: 'tabPress', target: route.key, canPreventDefault: true });
        if (!on && !e.defaultPrevented) navigateToTab(route.key);
      },
    };
  };

  const word = (name: string, label: string, spoken: string) => {
    const { on, press } = tab(name);
    return (
      <Pressable
        key={name}
        testID={`tab-${name}`}
        accessibilityRole="tab"
        accessibilityLabel={spoken}
        accessibilityState={{ selected: on }}
        onPress={press}
        style={({ pressed }) => [styles.item, pressed && { opacity: 0.6 }]}>
        <View style={[styles.word, on && { borderBottomColor: C.ink }]}>
          <Txt v="nav" color={on ? C.ink : C.muted} numberOfLines={1}>
            {label}
          </Txt>
        </View>
      </Pressable>
    );
  };

  const home = tab('index');
  return (
    <View style={[styles.bar, { paddingBottom: padBottom(insets.bottom) }]} accessibilityRole="tablist">
      <View style={styles.side}>
        {word('journal', t.navJournal, t.tabJournal)}
        {word('saved', t.navOutfits, t.myOutfits)}
      </View>
      <Pressable
        testID="tab-index"
        accessibilityRole="tab"
        accessibilityLabel={t.tabToday}
        accessibilityState={{ selected: home.on }}
        onPress={home.press}
        style={({ pressed }) => [styles.logo, pressed && { opacity: 0.6 }]}>
        <LogoMark width={36} color={home.on ? undefined : C.ink} />
      </Pressable>
      <View style={styles.side}>
        {word('wardrobe', t.navWardrobe, t.tabWardrobe)}
        {word('profile', t.navProfile, t.tabProfile)}
      </View>
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    bar: {
      flexDirection: 'row',
      alignItems: 'center',
      paddingTop: S.xs,
      paddingHorizontal: S.sm,
      backgroundColor: C.paper,
      borderTopWidth: 1,
      borderTopColor: C.rule,
    },
    side: { flex: 1, flexDirection: 'row', justifyContent: 'space-around' },
    item: { minHeight: ITEM_H, minWidth: 44, alignItems: 'center', justifyContent: 'center' },
    word: { paddingHorizontal: 2, paddingBottom: 4, paddingTop: 6, borderBottomWidth: 1.5, borderBottomColor: 'transparent' },
    logo: { width: 60, minHeight: ITEM_H, alignItems: 'center', justifyContent: 'center' },
  }),
);
