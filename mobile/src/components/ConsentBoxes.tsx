import Feather from '@expo/vector-icons/Feather';
import * as WebBrowser from 'expo-web-browser';
import { Pressable, StyleSheet, View } from 'react-native';

import { legalUrl } from '@/lib/api';
import type { Boxes } from '@/lib/consent';
import { useLocale, useT } from '@/lib/i18n';
import { S, makeStyles, useColors } from '@/lib/theme';
import { tap, Txt } from './ui';

/** What an account agrees to, each on its own and none ticked beforehand: the terms, and having read the KVKK notice. */
export function ConsentBoxes({ value, onChange }: { value: Boxes; onChange: (b: Boxes) => void }) {
  const t = useT();
  const locale = useLocale();
  const open = (page: 'terms' | 'kvkk') => () => void WebBrowser.openBrowserAsync(legalUrl(page, locale));
  const flip = (k: keyof Boxes) => () => onChange({ ...value, [k]: !value[k] });
  return (
    <View style={{ marginTop: S.lg }}>
      <Box on={value.terms} onPress={flip('terms')} text={t.boxTerms} onLink={open('terms')} testID="box-terms" />
      <Box on={value.notice} onPress={flip('notice')} text={t.boxNotice} onLink={open('kvkk')} testID="box-notice" />
    </View>
  );
}

function Box({ on, onPress, text, onLink, testID }: { on: boolean; onPress: () => void; text: string[]; onLink: () => void; testID: string }) {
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
      accessibilityActions={[{ name: 'open', label: link }]}
      onAccessibilityAction={(e) => e.nativeEvent.actionName === 'open' && onLink()}
      onPress={() => {
        tap();
        onPress();
      }}
      style={styles.row}>
      <View style={[styles.box, on && styles.boxOn]}>{on && <Feather name="check" size={14} color={C.accentInk} />}</View>
      <Txt v="small" color={C.ink2} style={{ flex: 1 }}>
        {before}
        <Txt v="smallSemi" color={C.ink} style={styles.underline} onPress={onLink}>
          {link}
        </Txt>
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
    underline: { textDecorationLine: 'underline' },
  }),
);
