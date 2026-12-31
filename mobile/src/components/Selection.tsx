import Feather from '@expo/vector-icons/Feather';
import { useState } from 'react';
import { Alert, Platform, Pressable, StyleSheet, View } from 'react-native';

import { letGo } from '@/lib/discoverStore';
import { fmt, useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { useStore } from '@/lib/store';
import { S, makeStyles, useColors } from '@/lib/theme';
import { Txt } from './ui';

/** Pick-several state shared by the day list and Saved. */
export function useSelection() {
  const [selecting, setSelecting] = useState(false);
  const [picked, setPicked] = useState<string[]>([]);
  return {
    selecting,
    picked,
    start: (first?: string) => {
      setSelecting(true);
      if (first) setPicked((p) => (p.includes(first) ? p : [...p, first]));
    },
    stop: () => {
      setSelecting(false);
      setPicked([]);
    },
    toggle: (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id])),
    setPicked,
  };
}

/** Asks, then deletes the journal entries (synced to the account as deletions). */
export function confirmDelete(ids: string[], t: ReturnType<typeof useT>, done: () => void) {
  if (!ids.length) return;
  const msg = fmt(ids.length === 1 ? t.deleteOneConfirm : t.deleteManyConfirm, { n: ids.length });
  const go = () => {
    const { entries, removeEntries } = useStore.getState();
    letGo(entries.filter((e) => ids.includes(e.id)));
    removeEntries(ids);
    track('entries_deleted');
    done();
  };
  if (Platform.OS === 'web') {
    if (globalThis.confirm?.(msg)) go();
    return;
  }
  Alert.alert(t.deleteTitle, msg, [
    { text: t.cancel, style: 'cancel' },
    { text: t.delete, style: 'destructive', onPress: go },
  ]);
}

/** "Select" / "Done" text button. */
export function SelectToggle({ on, onPress }: { on: boolean; onPress: () => void }) {
  const t = useT();
  return (
    <Pressable accessibilityRole="button" onPress={onPress} style={{ minWidth: 44, minHeight: 44, paddingHorizontal: 4, alignItems: 'center', justifyContent: 'center' }}>
      <Txt v="smallSemi" style={{ textDecorationLine: 'underline' }}>
        {on ? t.done : t.select}
      </Txt>
    </Pressable>
  );
}

/** "3 selected · Select all" line under a list in select mode. */
export function SelectBar({ count, total, onAll }: { count: number; total: number; onAll: (all: boolean) => void }) {
  const C = useColors();
  const t = useT();
  const styles = useStyles();
  return (
    <View style={styles.bar}>
      <Txt v="small" color={C.textDim} style={{ flex: 1 }}>
        {count ? fmt(t.selectedCount, { n: count }) : t.selectHint}
      </Txt>
      <Pressable accessibilityRole="button" onPress={() => onAll(count !== total)} style={{ minHeight: 44, minWidth: 44, justifyContent: 'center', marginVertical: -12 }}>
        <Txt v="smallSemi">{count === total ? t.selectNone : t.selectAll}</Txt>
      </Pressable>
    </View>
  );
}

/** Round tick shown on a row or card in select mode. */
export function Check({ on }: { on: boolean }) {
  const C = useColors();
  const styles = useStyles();
  return (
    <View style={[styles.check, on && styles.checkOn]}>{on && <Feather name="check" size={14} color={C.onBrand} />}</View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    bar: { flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.sm, marginBottom: S.xs },
    check: {
      width: 24,
      height: 24,
      borderRadius: 12,
      borderWidth: 1.5,
      borderColor: C.muted,
      backgroundColor: C.photoFrame,
      alignItems: 'center',
      justifyContent: 'center',
    },
    checkOn: { backgroundColor: C.brand, borderColor: C.brand },
  }),
);
