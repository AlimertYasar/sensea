import Feather from '@expo/vector-icons/Feather';
import { router } from 'expo-router';
import { Linking, Pressable, StyleSheet, View } from 'react-native';

import { fmt, useLocale, useT } from '@/lib/i18n';
import { manageUrl, purchasesAvailable } from '@/lib/purchases';
import { onDay, type RightsPanel as Panel } from '@/lib/rights';
import { useSession } from '@/lib/session';
import { useStore } from '@/lib/store';
import { R, S, makeStyles, mix, useColors } from '@/lib/theme';
import { Button, tap, Txt, useLargeText } from './ui';

/** The plan and what is left of it: the only filled box in Profile. */
export function RightsPanel({ panel }: { panel: Panel }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const large = useLargeText();
  const tier = useStore((s) => s.tier);
  const webBilling = useSession((s) => s.account?.web_billing);
  const { plan, meters, date, loading, points } = panel;
  const paid = plan !== 'free';

  const manage = () => {
    tap();
    if (tier !== 'free' && purchasesAvailable && !webBilling) void Linking.openURL(manageUrl!);
    else router.push('/paywall');
  };

  return (
    <View style={styles.panel} testID="rights">
      <View style={styles.head}>
        <View style={{ flex: 1, minWidth: 0 }}>
          <Txt v="bodySemi" accessibilityRole="header">
            {paid ? t.tierName[plan] : t.planFree}
          </Txt>
          {/* while loading, room for the date: the name must not move when it comes */}
          {(date || (loading && paid)) && (
            <Txt v="small" color={C.muted} aria-hidden={!date}>
              {date ? fmt(date.kind === 'renews' ? t.planRenews : t.planEnds, { day: onDay(date.at, locale) }) : ' '}
            </Txt>
          )}
        </View>
        {paid && (
          <Pressable accessibilityRole="button" onPress={manage} style={({ pressed }) => [styles.manage, pressed && { opacity: 0.6 }]}>
            <Txt v="smallSemi" style={styles.link}>
              {t.planManage}
            </Txt>
          </Pressable>
        )}
      </View>
      {meters.length > 0 && (
        <View style={[styles.meters, large && styles.stacked]}>
          {meters.map(({ kind, left, limit, part }) => {
            const label = fmt(t.planLeft[kind], { n: left ?? 2 });
            return (
              <View key={kind} style={large ? null : styles.meter} testID={`left-${kind}`} aria-busy={left === null}>
                <Txt v="h2" style={styles.number}>
                  {left ?? ' '}
                </Txt>
                <Txt v="small">{label}</Txt>
                <View
                  style={[styles.track, left !== null && !limit && { opacity: 0 }]}
                  {...(left !== null &&
                    limit && {
                      accessible: true,
                      accessibilityRole: 'progressbar' as const,
                      accessibilityLabel: label,
                      accessibilityValue: { min: 0, max: limit, now: Math.min(left, limit) },
                      'aria-valuemin': 0,
                      'aria-valuemax': limit,
                      'aria-valuenow': Math.min(left, limit),
                    })}>
                  <View style={[styles.fill, { width: `${part * 100}%` }]} />
                </View>
              </View>
            );
          })}
        </View>
      )}
      {points !== null && (
        <Pressable
          accessibilityRole="button"
          testID="rights-points"
          onPress={() => {
            tap();
            router.push('/settings/points');
          }}
          style={({ pressed }) => [styles.points, meters.length > 0 && styles.line, pressed && { opacity: 0.6 }]}>
          <Txt v="body" style={{ flex: 1 }}>
            {points > 0 ? fmt(t.pointsHave, { n: points }) : t.pointsNone}
          </Txt>
          <Feather name="chevron-right" size={18} color={C.textFaint} />
        </Pressable>
      )}
      {!paid && <Button label={t.plansSee} onPress={() => router.push('/paywall')} style={{ marginTop: S.xs }} />}
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    panel: {
      marginTop: S.sm,
      borderRadius: R.panel,
      backgroundColor: C.scheme === 'light' ? mix(C.paper2, C.paper3, 0.3) : C.paper3,
      paddingTop: 14,
      paddingHorizontal: 18,
      paddingBottom: 16,
      gap: 10,
    },
    head: { flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 44 },
    manage: { minHeight: 44, minWidth: 44, alignItems: 'flex-end', justifyContent: 'center' },
    link: { textDecorationLine: 'underline' },
    meters: { flexDirection: 'row', gap: 20 },
    stacked: { flexDirection: 'column', gap: S.lg },
    meter: { flex: 1, minWidth: 0 },
    number: { fontVariant: ['tabular-nums'] },
    points: { flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 48 },
    line: { borderTopWidth: 1, borderTopColor: mix(C.rule, C.outline, 0.4), marginTop: 4 },
    track: { height: 4, borderRadius: 2, marginTop: 8, overflow: 'hidden', backgroundColor: mix(C.rule, C.outline, 0.4) },
    fill: { height: 4, borderRadius: 2, backgroundColor: C.accent },
  }),
);
