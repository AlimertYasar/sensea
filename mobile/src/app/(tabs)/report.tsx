import { useLocalSearchParams } from 'expo-router';
import { useEffect, useMemo } from 'react';
import { Platform, Share, StyleSheet, View } from 'react-native';

import { Button, Screen, TopBar, Txt } from '@/components/ui';
import { EMOTION_COLOR } from '@/lib/catalog';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { summarizeMonth } from '@/lib/insights';
import { track } from '@/lib/monitoring';
import { FAMILY_SWATCH, type Family } from '@/lib/prefs';
import { useStore } from '@/lib/store';
import { F, R, S, makeStyles, readableOn, useColors } from '@/lib/theme';

/** Monthly mood report: the month's main feeling, how the days went, and the colours of the good days. */
export default function Report() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const { m } = useLocalSearchParams<{ m?: string }>();
  const off = Math.min(0, Number(m) || 0);
  const entries = useStore((s) => s.entries);
  const r = useMemo(() => summarizeMonth(entries, off), [entries, off]);
  const month = new Date(r.start).toLocaleDateString(locale === 'tr' ? 'tr-TR' : 'en-GB', { month: 'long', year: 'numeric' });
  const monthName = new Date(r.start).toLocaleDateString(locale === 'tr' ? 'tr-TR' : 'en-GB', { month: 'long' });
  const cap = (x: string) => x.charAt(0).toLocaleUpperCase(locale) + x.slice(1);

  useEffect(() => {
    track('report_view');
  }, []);

  const delta = r.prevPositive == null ? null : Math.round((r.positive - r.prevPositive) * 100);
  const trend = delta == null ? null : Math.abs(delta) < 5 ? t.reportSame : delta > 0 ? fmt(t.reportUp, { n: delta }) : fmt(t.reportDown, { n: -delta });

  const share = async () => {
    if (!r.top) return;
    const message = fmt(t.reportShareText, {
      month: cap(monthName),
      emotion: t.emotion[r.top].toLocaleLowerCase(locale),
      readings: r.readings,
      days: r.days,
      colors: r.worn.slice(0, 3).map((f) => t.colorNames[f].toLocaleLowerCase(locale)).join(', '),
    });
    try {
      if (Platform.OS === 'web') {
        const nav = globalThis.navigator as Navigator | undefined;
        if (nav?.share) await nav.share({ text: message });
        else await nav?.clipboard?.writeText(message);
      } else await Share.share({ message });
    } catch {}
  };

  return (
    <Screen>
      <TopBar title={fmt(t.reportTitle, { month: cap(month) })} />

      {r.readings === 0 || !r.top ? (
        <Txt v="body" color={C.textDim} style={{ marginTop: S.xl }}>
          {t.reportEmpty}
        </Txt>
      ) : (
        <>
          <View style={[styles.hero, { backgroundColor: EMOTION_COLOR[r.top] }]}>
            <Txt v="label" color={readableOn(EMOTION_COLOR[r.top])} style={{ opacity: 0.75 }}>
              {cap(month).toLocaleUpperCase(locale)}
            </Txt>
            <Txt style={[styles.headline, { color: readableOn(EMOTION_COLOR[r.top]) }]}>
              {fmt(t.reportHeadline, { month: cap(monthName), emotion: t.emotion[r.top].toLocaleLowerCase(locale) })}
            </Txt>
          </View>

          <View style={styles.stats}>
            {[
              [t.reportReadings, r.readings],
              [t.reportDays, r.days],
              [t.reportStreak, fmt(r.streak === 1 ? t.reportDayUnit : t.reportDaysUnit, { n: r.streak })],
            ].map(([label, v]) => (
              <View key={String(label)} style={{ flex: 1 }}>
                <Txt v="small" color={C.textDim}>
                  {label}
                </Txt>
                <Txt style={styles.stat}>{v}</Txt>
              </View>
            ))}
          </View>
          {trend && (
            <Txt v="body" style={{ marginTop: S.md }}>
              {trend}
            </Txt>
          )}

          <View style={styles.block}>
            <Txt v="h3">{t.reportFeelings}</Txt>
            <View style={styles.bar}>
              {r.feelings.map((f) => (
                <View key={f.key} style={{ flex: f.days, backgroundColor: EMOTION_COLOR[f.key] }} />
              ))}
            </View>
            {r.feelings.map((f) => (
              <View key={f.key} style={styles.legendRow}>
                <View style={[styles.dot, { backgroundColor: EMOTION_COLOR[f.key] }]} />
                <Txt v="body" style={{ flex: 1 }}>
                  {t.emotion[f.key]}
                </Txt>
                <Txt v="body" color={C.textDim}>
                  {fmt(f.days === 1 ? t.reportDayUnit : t.reportDaysUnit, { n: f.days })}
                </Txt>
              </View>
            ))}
          </View>

          {r.happyColors.length > 0 && (
            <View style={styles.block}>
              <Txt v="h3">{t.reportHappyColors}</Txt>
              <Txt v="small" color={C.textDim} style={{ marginTop: 4 }}>
                {t.reportHappyHint}
              </Txt>
              <Swatches fams={r.happyColors} />
            </View>
          )}

          {r.worn.length > 0 && (
            <View style={styles.block}>
              <Txt v="h3">{t.reportWorn}</Txt>
              <Swatches fams={r.worn} />
            </View>
          )}

          <Button label={t.reportShare} icon="share" kind="ghost" onPress={share} style={{ marginTop: S.xl }} />
        </>
      )}
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    hero: { marginTop: S.md, padding: S.xl, borderRadius: R.card, gap: S.md },
    headline: { fontFamily: F.display, fontSize: 30, lineHeight: 34, letterSpacing: -0.8 },
    stats: { flexDirection: 'row', marginTop: S.xl, paddingTop: S.lg, borderTopWidth: 1, borderTopColor: C.line },
    stat: { fontFamily: F.display, fontSize: 26, lineHeight: 32, color: C.text, marginTop: 2 },
    block: { marginTop: S.xl, paddingTop: S.xl, borderTopWidth: 1, borderTopColor: C.line },
    bar: { flexDirection: 'row', height: 14, borderRadius: 4, overflow: 'hidden', marginTop: S.md, marginBottom: S.sm, gap: 2 },
    legendRow: { flexDirection: 'row', alignItems: 'center', gap: S.md, paddingVertical: 6 },
    dot: { width: 12, height: 12, borderRadius: 3 },
    swatches: { flexDirection: 'row', flexWrap: 'wrap', gap: S.md, marginTop: S.md },
    swatch: { width: 52, height: 52, borderRadius: 26, borderWidth: 1, borderColor: C.line },
  }),
);

function Swatches({ fams }: { fams: Family[] }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  return (
    <View style={styles.swatches}>
      {fams.map((f) => (
        <View key={f} style={{ alignItems: 'center', gap: 6, width: 64 }}>
          <View style={[styles.swatch, { backgroundColor: FAMILY_SWATCH[f] }]} />
          <Txt v="tiny" color={C.textDim} numberOfLines={1}>
            {t.colorNames[f]}
          </Txt>
        </View>
      ))}
    </View>
  );
}
