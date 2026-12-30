import Feather from '@expo/vector-icons/Feather';
import { useIsFocused } from 'expo-router';
import { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import { Button, Sheet, Txt } from '@/components/ui';
import { cheerBadge, isCheered } from '@/lib/challenges';
import { useT } from '@/lib/i18n';
import { useStore } from '@/lib/store';
import { S, makeStyles, useColors } from '@/lib/theme';
import { useChallenges } from '@/lib/useChallenges';

const WAIT_MS = 700; // a sheet that is just closing goes first: iOS can't show two at once

/** All three done: said once a week, on whichever of the account's devices sees it first. `quiet`: something else is open. */
export function ChallengeCheer({ quiet = false }: { quiet?: boolean }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const focused = useIsFocused();
  const [open, setOpen] = useState(false);
  const { week, list, badges } = useChallenges();
  const id = week && list.length > 0 && list.every((c) => c.done) && !isCheered(badges, week.week) ? week.week : null;

  useEffect(() => {
    if (!id || !focused || quiet) return;
    const timer = setTimeout(() => {
      const { profile, setProfile } = useStore.getState();
      if (isCheered(profile.badges, id)) return;
      setProfile({ badges: [...profile.badges, cheerBadge(id)] });
      setOpen(true);
    }, WAIT_MS);
    return () => clearTimeout(timer);
  }, [id, focused, quiet]);

  return (
    <Sheet visible={open} onClose={() => setOpen(false)} title={t.challengesAll}>
      <View style={styles.row} accessibilityLiveRegion="polite">
        <View style={styles.medal}>
          <Feather name="award" size={22} color={C.accentInk} />
        </View>
        <Txt v="body" style={{ flex: 1 }}>
          {t.challengesAllBadge}
        </Txt>
      </View>
      <Button label={t.challengesAllOk} onPress={() => setOpen(false)} style={{ marginTop: S.xl }} />
    </Sheet>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    row: { flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.md },
    medal: { width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center', backgroundColor: C.accent },
  }),
);
