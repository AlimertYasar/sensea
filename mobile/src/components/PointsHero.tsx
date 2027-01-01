import { useMemo, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { fmt, useT } from '@/lib/i18n';
import { headline, pointLights, type PointsView } from '@/lib/points';
import { S, makeStyles, useColors } from '@/lib/theme';
import { MoodLight } from './MoodLight';
import { Screen, TopBar, Txt } from './ui';

const H = 300; // on a phone with a notch; taller when the words need it
const LIGHT = 72; // the light's own room under the words
const FADE = 28;

/** The Points page's top: the balance on the night, and a golden thread of light for every point. */
export function PointsScreen({ view, children }: { view: PointsView | null; children: React.ReactNode }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const insets = useSafeAreaInsets();
  const [textEnd, setTextEnd] = useState(128);
  const height = Math.max(H - 47 + insets.top, insets.top + textEnd + LIGHT + FADE + 24);
  const centre = height - FADE - LIGHT / 2 - 8;
  const total = view?.total ?? 0;
  const ribbons = useMemo(() => pointLights(total, centre, height), [total, centre, height]);
  const words = view && headline(t, view);
  return (
    <Screen edges={['bottom']} nightHeight={height}>
      <View style={[styles.hero, { height }]}>
        {/* drawn once the balance is known: a thread must not look lost while it is read */}
        <MoodLight ribbons={view ? ribbons : []} fourLayer noGrain height={height} fadeTo={C.paper} solid={(height - FADE) / height} style={StyleSheet.absoluteFill} />
        <View style={{ marginTop: insets.top }} onLayout={(e) => setTextEnd(Math.round(e.nativeEvent.layout.height))}>
          <TopBar tint={C.nightInk} />
          <Txt v="h1" color={C.nightInk} accessibilityRole="header" testID="points-total">
            {words ? fmt(...words.title) : t.pointsTitle}
          </Txt>
          {words?.lines.map(([text, vars]) => (
            <Txt key={text} v="body" color={C.nightMuted} style={styles.line}>
              {fmt(text, vars ?? {})}
            </Txt>
          ))}
        </View>
      </View>
      {children}
    </Screen>
  );
}

const useStyles = makeStyles(() =>
  StyleSheet.create({
    hero: { marginHorizontal: -S.gutter, paddingHorizontal: S.gutter, overflow: 'hidden' },
    line: { marginTop: 2 },
  }),
);
