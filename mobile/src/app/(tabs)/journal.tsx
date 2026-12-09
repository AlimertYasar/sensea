import Feather from '@expo/vector-icons/Feather';
import { router } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { Garment } from '@/components/garments';
import { MoodSwatch } from '@/components/MoodSwatch';
import { Check, confirmDelete, SelectBar, SelectToggle, useSelection } from '@/components/Selection';
import { Button, IconButton, Screen, tap, TopBar, Txt } from '@/components/ui';
import { EMOTION_COLOR } from '@/lib/catalog';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { summarizeMonth } from '@/lib/insights';
import { groupByDay, isSaved, monthGrid, type DayCell } from '@/lib/journal';
import { track } from '@/lib/monitoring';
import { useStore } from '@/lib/store';
import { HEART, R, S, makeStyles, readableOn, useColors } from '@/lib/theme';
import type { Entry } from '@/lib/types';

const DAY = 86400000;

/** Journal: a month calendar, each day in the colour of its main feeling. Tap a day to see its outfits. */
export default function Journal() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const lc = locale === 'tr' ? 'tr-TR' : 'en-GB';
  const entries = useStore((s) => s.entries);
  const [monthOff, setMonthOff] = useState(0);
  const [picked, setPicked] = useState<string | null>(null); // selected day key
  const sel = useSelection();

  useEffect(() => {
    track('weekly_view');
  }, []);

  const byDay = useMemo(() => groupByDay(entries), [entries]);
  const month = useMemo(() => monthGrid(byDay, monthOff), [byDay, monthOff]);
  const report = useMemo(() => summarizeMonth(entries, monthOff), [entries, monthOff]);
  const monthTitle = new Date(month.start).toLocaleDateString(lc, { month: 'long', year: 'numeric' });
  const weekdayNames = useMemo(() => {
    const base = new Date(2024, 0, 1); // a Monday
    return Array.from({ length: 7 }, (_, i) => new Date(base.getTime() + i * DAY).toLocaleDateString(lc, { weekday: 'narrow' }));
  }, [lc]);

  const dayCell = useMemo(() => {
    for (const row of month.rows) for (const c of row) if (c && c.key === picked) return c;
    return null;
  }, [month, picked]);
  const dayList = dayCell?.entries ?? [];

  const open = (e: Entry) => router.push({ pathname: '/result/[id]', params: { id: e.id } });
  const pickDay = (c: DayCell) => {
    tap();
    sel.stop();
    if (c.entries.length === 1) return open(c.entries[0]); // one outfit that day: open it straight away
    setPicked(picked === c.key ? null : c.key);
  };
  const goMonth = (d: number) => {
    setMonthOff(monthOff + d);
    setPicked(null);
    sel.stop();
  };
  const time = (ts: number) => new Date(ts).toLocaleTimeString(lc, { hour: '2-digit', minute: '2-digit' });
  const total = report.feelings.reduce((n, f) => n + f.days, 0);

  return (
    <Screen>
      <TopBar right={<IconButton icon="heart" label={t.favorites} onPress={() => router.push('/saved')} />} />
      <Txt v="h1" accessibilityRole="header" style={{ marginBottom: S.lg }}>
        {t.tabJournal}
      </Txt>

      <View style={styles.monthHead}>
        <Txt v="h3" style={{ flex: 1, textTransform: 'capitalize' }}>
          {monthTitle}
        </Txt>
        <Pressable accessibilityRole="button" accessibilityLabel={t.prevMonth} hitSlop={6} onPress={() => goMonth(-1)} style={styles.navBtn}>
          <Feather name="chevron-left" size={22} color={C.text} />
        </Pressable>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={t.nextMonth}
          hitSlop={6}
          disabled={monthOff >= 0}
          onPress={() => goMonth(1)}
          style={[styles.navBtn, monthOff >= 0 && { opacity: 0.3 }]}>
          <Feather name="chevron-right" size={22} color={C.text} />
        </Pressable>
      </View>
      <View style={styles.calRow}>
        {weekdayNames.map((n, i) => (
          <Txt key={i} v="tiny" color={C.textDim} style={styles.wd}>
            {n}
          </Txt>
        ))}
      </View>
      {month.rows.map((row, ri) => (
        <View key={ri} style={styles.calRow}>
          {row.map((c, ci) => {
            if (!c) return <View key={ci} style={styles.cellWrap} />;
            const color = c.dominant ? EMOTION_COLOR[c.dominant] : null;
            const ink = color ? readableOn(color) : c.future ? C.textFaint : C.textDim;
            const on = c.key === picked;
            return (
              <View key={ci} style={[styles.cellWrap, on && styles.cellPicked]}>
                <Pressable
                  disabled={!c.entries.length}
                  onPress={() => pickDay(c)}
                  accessibilityRole={c.entries.length ? 'button' : undefined}
                  accessibilityState={c.entries.length ? { selected: on } : undefined}
                  accessibilityLabel={
                    c.dominant ? `${c.day}, ${t.emotion[c.dominant]}, ${fmt(t.dayEntries, { n: c.entries.length })}` : String(c.day)
                  }
                  style={[styles.cell, color ? { backgroundColor: color } : c.future ? styles.cellFuture : styles.cellEmpty]}>
                  <Txt v="smallSemi" color={ink} maxFontSizeMultiplier={1.3}>
                    {c.day}
                  </Txt>
                  {(c.today || c.entries.length > 1) && (
                    <View style={styles.dots}>
                      {c.entries.length > 1 ? (
                        c.entries.slice(0, 3).map((e) => <View key={e.id} style={[styles.dot, { backgroundColor: ink }]} />)
                      ) : (
                        <View style={[styles.dot, { backgroundColor: color ? ink : C.text }]} />
                      )}
                    </View>
                  )}
                </Pressable>
              </View>
            );
          })}
        </View>
      ))}

      {dayCell && dayList.length > 0 ? (
        <View style={styles.section}>
          <View style={styles.dayHead}>
            <Txt v="h3" style={{ flex: 1 }}>
              {new Date(dayCell.ts).toLocaleDateString(lc, { day: 'numeric', month: 'long', weekday: 'long' })}
            </Txt>
            <SelectToggle on={sel.selecting} onPress={() => (sel.selecting ? sel.stop() : sel.start())} />
            <IconButton
              icon="x"
              label={t.close}
              onPress={() => {
                setPicked(null);
                sel.stop();
              }}
            />
          </View>
          {sel.selecting && (
            <SelectBar
              count={sel.picked.length}
              total={dayList.length}
              onAll={(all) => sel.setPicked(all ? dayList.map((e) => e.id) : [])}
            />
          )}
          {dayList.map((e) => {
            const idx = isSaved(e, 1) && !isSaved(e, 0) ? 1 : 0;
            const o = e.rec.outfits[idx] ?? e.rec.outfits[0];
            const hero = o.items.find((i) => i.slot === 'top' || i.slot === 'one_piece') ?? o.items[0];
            const saved = e.rec.outfits.some((_, i) => isSaved(e, i));
            return (
              <Pressable
                key={e.id}
                onPress={() => (sel.selecting ? sel.toggle(e.id) : open(e))}
                onLongPress={() => sel.start(e.id)}
                accessibilityState={sel.selecting ? { checked: sel.picked.includes(e.id) } : undefined}
                style={({ pressed }) => [styles.row, pressed && { opacity: 0.7 }]}>
                {sel.selecting && <Check on={sel.picked.includes(e.id)} />}
                <MoodSwatch emotions={e.rec.emotions} height={52} radius={6} style={{ width: 40 }} />
                <View style={{ flex: 1, minWidth: 0 }}>
                  <Txt v="tiny" color={C.textFaint}>
                    {time(e.createdAt)}
                  </Txt>
                  <Txt v="bodySemi" numberOfLines={1}>
                    {t.emotion[e.rec.dominant]} · {o.title}
                  </Txt>
                  <Txt v="small" color={C.textDim} numberOfLines={1}>
                    “{e.text}”
                  </Txt>
                </View>
                {saved && <Feather name="heart" size={14} color={HEART} />}
                <View style={styles.thumb}>
                  <Garment type={hero.type} color={hero.color_hex} size={38} />
                </View>
              </Pressable>
            );
          })}
          {sel.selecting && sel.picked.length > 0 && (
            <Button
              label={fmt(t.deleteSelected, { n: sel.picked.length })}
              icon="trash-2"
              onPress={() => confirmDelete(sel.picked, t, sel.stop)}
              style={{ marginTop: S.lg }}
            />
          )}
        </View>
      ) : (
        <View style={styles.section}>
          <Txt v="h3">{t.monthSummary}</Txt>
          {report.readings === 0 ? (
            <Txt v="small" color={C.textDim} style={{ marginTop: S.sm }}>
              {entries.length ? t.monthEmpty : t.journalEmpty}
            </Txt>
          ) : (
            <>
              <View style={styles.summary}>
                <View style={{ flex: 1.3, minWidth: 0 }}>
                  <Txt v="small" color={C.textDim}>
                    {t.dominantFeeling}
                  </Txt>
                  <View style={styles.domLine}>
                    {report.top && <View style={[styles.domDot, { backgroundColor: EMOTION_COLOR[report.top] }]} />}
                    <Txt v="h2" style={{ flexShrink: 1 }}>
                      {report.top ? t.emotion[report.top] : '—'}
                    </Txt>
                  </View>
                </View>
                <View style={styles.vRule} />
                <View style={{ flex: 1, minWidth: 0 }}>
                  <Txt v="small" color={C.textDim}>
                    {t.readingsCount}
                  </Txt>
                  <Txt v="h2" style={{ marginTop: 2 }}>
                    {report.readings}
                  </Txt>
                  <Txt v="tiny" color={C.textDim}>
                    {fmt(t.daysLogged, { n: report.days })}
                  </Txt>
                </View>
              </View>
              <View style={styles.mixBar} accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
                {report.feelings.map((f) => (
                  <View key={f.key} style={{ flex: f.days / total, backgroundColor: EMOTION_COLOR[f.key] }} />
                ))}
              </View>
              <Txt v="tiny" color={C.textDim} style={{ marginTop: S.sm }}>
                {t.calendarHint}
              </Txt>
            </>
          )}
          <Pressable
            accessibilityRole="button"
            onPress={() => router.push({ pathname: '/report', params: { m: String(monthOff) } })}
            style={({ pressed }) => [styles.reportRow, pressed && { opacity: 0.7 }]}>
            <Feather name="bar-chart-2" size={18} color={C.text} />
            <Txt v="bodySemi" style={{ flex: 1 }}>
              {t.reportOpen}
            </Txt>
            <Feather name="chevron-right" size={20} color={C.textFaint} />
          </Pressable>
        </View>
      )}
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    monthHead: { flexDirection: 'row', alignItems: 'center', marginBottom: S.xs },
    navBtn: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center' },
    calRow: { flexDirection: 'row', gap: 4, marginTop: 4 },
    wd: { flex: 1, textAlign: 'center' },
    cellWrap: { flex: 1, aspectRatio: 1, borderRadius: 10, padding: 2, borderWidth: 2, borderColor: 'transparent' },
    cellPicked: { borderColor: C.text },
    cell: { flex: 1, borderRadius: 7, alignItems: 'center', justifyContent: 'center' },
    cellEmpty: { backgroundColor: C.surfaceHigh },
    cellFuture: { borderWidth: 1, borderColor: C.line },
    dots: { position: 'absolute', bottom: 5, flexDirection: 'row', gap: 3 },
    dot: { width: 4, height: 4, borderRadius: 2 },
    section: { marginTop: S.xl, paddingTop: S.lg, borderTopWidth: 1, borderTopColor: C.line },
    dayHead: { flexDirection: 'row', alignItems: 'center', gap: S.xs },
    summary: { flexDirection: 'row', gap: S.lg, marginTop: S.md },
    domLine: { flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 2 },
    domDot: { width: 12, height: 12, borderRadius: 6 },
    vRule: { width: 1, backgroundColor: C.line },
    mixBar: { flexDirection: 'row', height: 10, borderRadius: 5, overflow: 'hidden', marginTop: S.lg, gap: 2 },
    reportRow: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: S.md,
      marginTop: S.lg,
      paddingHorizontal: S.lg,
      minHeight: 56,
      borderRadius: R.card,
      backgroundColor: C.surface,
      borderWidth: 1,
      borderColor: C.line,
    },
    row: { flexDirection: 'row', alignItems: 'center', gap: S.md, paddingVertical: 12, borderBottomWidth: 1, borderBottomColor: C.line },
    thumb: { width: 50, height: 50, borderRadius: R.input, backgroundColor: C.board, alignItems: 'center', justifyContent: 'center' },
  }),
);
