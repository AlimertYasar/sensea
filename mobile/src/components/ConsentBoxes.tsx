import Feather from '@expo/vector-icons/Feather';
import * as WebBrowser from 'expo-web-browser';
import { Pressable, StyleSheet, View } from 'react-native';

import { legalUrl } from '@/lib/api';
import type { Boxes } from '@/lib/consent';
import { useLocale, useT } from '@/lib/i18n';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import { tap, Txt } from './ui';

/**
 * What a new account agrees to, each on its own, none ticked beforehand: the terms, having read the KVKK notice, age; and
 * apart from them the optional consent to AI (`askAi` false: already given on the permission screen).
 */
export function ConsentBoxes({ value, onChange, askAi }: { value: Boxes; onChange: (b: Boxes) => void; askAi: boolean }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const open = (page: 'terms' | 'kvkk' | 'consent') => () => void WebBrowser.openBrowserAsync(legalUrl(page, locale));
  const flip = (k: keyof Boxes) => () => onChange({ ...value, [k]: !value[k] });
  return (
    <View style={{ marginTop: S.lg }}>
      <Box on={value.terms} onPress={flip('terms')} text={t.boxTerms} onLink={open('terms')} testID="box-terms" />
      <Box on={value.notice} onPress={flip('notice')} text={t.boxNotice} onLink={open('kvkk')} testID="box-notice" />
      <Box on={value.age} onPress={flip('age')} text={[t.boxAge]} testID="box-age" />
      {askAi && (
        <View style={styles.optional}>
          <Box on={value.ai} onPress={flip('ai')} text={[t.boxAi]} testID="box-ai" />
          <Pressable accessibilityRole="link" onPress={open('consent')} style={styles.link}>
            <Txt v="smallSemi" style={styles.underline}>
              {t.boxAiLink}
            </Txt>
          </Pressable>
          <Txt v="small" color={C.muted}>
            {t.boxAiNote}
          </Txt>
        </View>
      )}
    </View>
  );
}

function Box({ on, onPress, text, onLink, testID }: { on: boolean; onPress: () => void; text: string[]; onLink?: () => void; testID: string }) {
  const C = useColors();
  const styles = useStyles();
  const [before, link, after] = text;
  return (
    <Pressable
      testID={testID}
      accessibilityRole="checkbox"
      accessibilityLabel={text.join('')}
      accessibilityState={{ checked: on }}
      aria-checked={on}
      // a screen reader sees one checkbox: the text it links to is offered as an action
      accessibilityActions={onLink ? [{ name: 'open', label: link }] : undefined}
      onAccessibilityAction={onLink ? (e) => e.nativeEvent.actionName === 'open' && onLink() : undefined}
      onPress={() => {
        tap();
        onPress();
      }}
      style={styles.row}>
      <View style={[styles.box, on && styles.boxOn]}>{on && <Feather name="check" size={14} color={C.accentInk} />}</View>
      <Txt v="small" color={C.ink2} style={{ flex: 1 }}>
        {before}
        {!!link && (
          <Txt v="smallSemi" color={C.ink} style={styles.underline} onPress={onLink}>
            {link}
          </Txt>
        )}
        {after}
      </Txt>
    </Pressable>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    row: { flexDirection: 'row', gap: S.md, alignItems: 'flex-start', minHeight: 44, paddingVertical: 10 },
    box: { width: 22, height: 22, borderRadius: 6, borderWidth: 1.5, borderColor: C.muted, alignItems: 'center', justifyContent: 'center' },
    boxOn: { backgroundColor: C.accent, borderColor: C.accent },
    optional: { marginTop: S.md, paddingHorizontal: S.lg, paddingTop: S.xs, paddingBottom: S.lg, borderRadius: R.card, borderWidth: 1, borderColor: C.outline },
    link: { minHeight: 44, justifyContent: 'center', alignSelf: 'flex-start', marginLeft: 22 + S.md },
    underline: { textDecorationLine: 'underline' },
  }),
);
