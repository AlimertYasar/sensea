import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import Svg, { Defs, G, LinearGradient, Path, Stop } from 'react-native-svg';

import { EMOTION_COLOR } from '@/lib/catalog';
import { useT } from '@/lib/i18n';
import { LIGHT, R, makeStyles, useColors } from '@/lib/theme';
import { tap, Txt } from './ui';

// two lights that meet, in a 150 x 76 box
const LIGHTS = [
  { id: 'invite-calm', color: EMOTION_COLOR.calm, d: 'M0 62C46 66 64 16 100 18S138 52 154 54' },
  { id: 'invite-happy', color: EMOTION_COLOR.happy, d: 'M0 12C44 8 62 58 98 58S136 22 154 20' },
];
const W = 150;
const H = 76;
/** Narrower than this, the lights would be a knot: they stay away. */
const MIN_W = 80;

/** Opens the invites. `offer`: an invite sent now really brings both sides something (`points`: a point instead of images). */
export function InviteBand({ offer, points }: { offer: boolean; points: boolean }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const [room, setRoom] = useState(0);
  const gift = points ? t.inviteBandPoint : t.inviteBandGift;
  const w = Math.min(room, W);
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={offer ? `${t.inviteBand}. ${gift}` : t.inviteBand}
      onPress={() => {
        tap();
        router.push('/settings/invite');
      }}
      style={({ pressed }) => [styles.band, pressed && { opacity: 0.8 }]}>
      <View style={styles.words}>
        <Txt v="bodySemi" color={C.nightInk}>
          {t.inviteBand}
        </Txt>
        {offer && (
          <Txt v="small" color={C.nightMuted}>
            {gift}
          </Txt>
        )}
      </View>
      {/* what the words leave free */}
      <View style={styles.lights} onLayout={(e) => setRoom(Math.floor(e.nativeEvent.layout.width))} aria-hidden importantForAccessibility="no-hide-descendants">
        {w >= MIN_W && (
          <Svg width={w} height={(w * H) / W} viewBox={`0 0 ${W} ${H}`} fill="none" strokeLinecap="round">
            <Defs>
              {LIGHTS.map(({ id, color }) => (
                <LinearGradient key={id} id={id} x1="0" x2={W} y1="0" y2="0" gradientUnits="userSpaceOnUse">
                  <Stop offset="0" stopColor={color} stopOpacity="0" />
                  <Stop offset="0.45" stopColor={color} stopOpacity="1" />
                </LinearGradient>
              ))}
            </Defs>
            {LIGHTS.map(({ id, d }) => (
              <G key={id} stroke={`url(#${id})`}>
                <Path d={d} strokeWidth={12} opacity={0.1} />
                <Path d={d} strokeWidth={5} opacity={0.2} />
                <Path d={d} strokeWidth={1.6} />
              </G>
            ))}
          </Svg>
        )}
      </View>
    </Pressable>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    band: {
      flexDirection: 'row',
      minHeight: H,
      marginTop: 12,
      borderRadius: R.panel,
      borderWidth: 1,
      borderColor: C.nightEdge,
      backgroundColor: LIGHT.nightLow, // the same night in both themes
      overflow: 'hidden',
    },
    words: { flexShrink: 1, justifyContent: 'center', gap: 2, paddingLeft: 17, paddingVertical: 12 },
    lights: { flex: 1, minWidth: 0, alignItems: 'flex-end', justifyContent: 'center' },
  }),
);
