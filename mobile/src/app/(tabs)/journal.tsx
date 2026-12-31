import Feather from '@expo/vector-icons/Feather';
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useMemo, useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { BrandBar } from '@/components/BrandBar';
import { Garment } from '@/components/garments';
import { MoodLight } from '@/components/MoodLight';
import { MoodSwatch } from '@/components/MoodSwatch';
import { Check, confirmDelete, SelectBar, SelectToggle, useSelection } from '@/components/Selection';
import { Button, IconButton, Screen, tap, Txt, TILE_SCALE, useLargeText } from '@/components/ui';
import { EMOTION_COLOR } from '@/lib/catalog';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { summarizeMonth } from '@/lib/insights';
import { feelingEntries, groupByDay, hasFeeling, isSaved, monthGrid, outfitHref, type DayCell } from '@/lib/journal';
import { track } from '@/lib/monitoring';
import { useStore } from '@/lib/store';
import { monthMoods, seedOf } from '@/lib/moodLight';
import { HEART, R, S, lit, inkOn, makeStyles, useColors } from '@/lib/theme';
import type { Entry } from '@/lib/types';
import { useNow } from '@/lib/useNow';

const DAY = 86400000;

/** Journal: a month calendar, each day in the colour of its main feeling. Tap a day to see its outfits. */
export default function Journal() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const large = useLargeText();
  const locale = useLocale();
  const lc = locale === 'tr' ? 'tr-TR' : 'en-GB';
  const entries = useStore((s) => s.entries);
  const [monthOff, setMonthOff] = useState(0);
  const [picked, setPicked] = useState<string | null>(null); // selected day key
  const sel = useSelection();

  useFocusEffect(
    useCallback(() => {
      track('weekly_view');
    }, []),
  );

  const now = useNow();
  const byDay = useMemo(() => groupByDay(entries), [entries]);
  const month = useMemo(() => monthGrid(byDay, monthOff, now), [byDay, monthOff, now]);
  const report = useMemo(() => summarizeMonth(entries, monthOff, now), [entries, monthOff, now]);
  const monthTitle = new Date(month.start).toLocaleDateString(lc, { month: 'long', year: 'numeric' });
  const weekdayNames = useMemo(() => {
    const base = new Date(2024, 0, 1); // a Monday
    return Array.from({ length: 7 }, (_, i) => new Date(base.getTime() + i * DAY).toLocaleDateString(lc, { weekday: 'short' }));
  }, [lc]);

  const dayCell = useMemo(() => {
    for (const row of month.rows) for (const c of row) if (c && c.key === picked) return c;
    return null;
  }, [month, picked]);
  const dayList = dayCell?.entries ?? [];

  const open = (e: Entry) => router.push(e.discover ? outfitHref({ entry: e, index: 0 }) : { pathname: '/result/[id]', params: { id: e.id } });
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
  const monthEnd = useMemo(() => {
    const d = new Date(month.start);
    return new Date(d.getFullYear(), d.getMonth() + 1, 1).getTime();
  }, [month.start]);
  const lightMoods = useMemo(() => monthMoods(feelingEntries(entries), month.start, monthEnd), [entries, month.start, monthEnd]);
  const monthName = new Date(month.start).toLocaleDateString(lc, { month: 'long' });

  return (
    <Screen>
      <BrandBar />
      <Txt v="display" accessibilityRole="header" style={{ marginTop: S.md }}>
        {t.tabJournal}
      </Txt>

      <View style={styles.monthHead}>
        <Txt v="h2" style={{ flex: 1, textTransform: 'capitalize' }}>
          {monthTitle}
        </Txt>
        <IconButton icon="chevron-left" label={t.prevMonth} onPress={() => goMonth(-1)} />
        <IconButton icon="chevron-right" label={t.nextMonth} disabled={monthOff >= 0} onPress={() => goMonth(1)} />
      </View>
      <View style={styles.calRow}>
        {weekdayNames.map((n, i) => (
          <Txt key={i} v="tiny" color={C.muted} style={styles.wd} numberOfLines={1}>
            {n}
          </Txt>
        ))}
      </View>
      {month.rows.map((row, ri) => (
        <View key={ri} style={styles.calRow}>
          {row.map((c, ci) => {
            if (!c) return <View key={ci} style={styles.cellWrap} />;
            const color = c.dominant ? EMOTION_COLOR[c.dominant] : null;
            const ink = color ? inkOn(color) : c.future ? C.rule : C.ink2;
            const on = c.key === picked;
            return (
              <View key={ci} style={[styles.cellWrap, c.today && styles.cellToday, on && !c.today && styles.cellPicked]}>
                <Pressable
                  disabled={!c.entries.length}
                  onPress={() => pickDay(c)}
                  accessibilityRole={c.entries.length ? 'button' : 'image'} // a day without one: only its label is read
                  accessibilityState={c.entries.length ? { selected: on } : undefined}
                  accessibilityLabel={
                    [c.day, c.today && t.dayToday, c.dominant && t.emotion[c.dominant], c.entries.length ? fmt(t.dayEntries, { n: c.entries.length }) : !c.future && t.dayNone].filter(Boolean).join(', ')
                  }
                  style={[styles.cell, color ? [styles.cellLit, { backgroundColor: color, shadowColor: color }] : c.entries.length ? styles.cellPlain : null]}>
                  <Txt v="title" color={ink} maxFontSizeMultiplier={1.3} style={styles.dayNum}>
                    {c.day}
                  </Txt>
                  {c.entries.length > 1 && (
                    <View style={styles.dots}>
                      {c.entries.slice(0, 3).map((e) => (
                        <View key={e.id} style={[styles.dot, { backgroundColor: ink }]} />
                      ))}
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
                accessibilityRole={sel.selecting ? 'checkbox' : 'button'}
                accessibilityState={sel.selecting ? { checked: sel.picked.includes(e.id) } : undefined}
                aria-checked={sel.selecting ? sel.picked.includes(e.id) : undefined}
                style={({ pressed }) => [styles.row, pressed && { opacity: 0.7 }]}>
                {sel.selecting && <Check on={sel.picked.includes(e.id)} />}
                {hasFeeling(e) ? (
                  <MoodSwatch emotions={e.rec.emotions} height={52} radius={6} style={{ width: 40 }} />
                ) : (
                  <View style={styles.noMood}>
                    <Feather name="compass" size={18} color={C.muted} />
                  </View>
                )}
                <View style={{ flex: 1, minWidth: 0 }}>
                  <Txt v="tiny" color={C.textFaint}>
                    {time(e.createdAt)}
                  </Txt>
                  <Txt v="bodySemi" numberOfLines={large ? 2 : 1}>
                    {hasFeeling(e) ? `${t.emotion[e.rec.dominant]} · ${o.title}` : o.title}
                  </Txt>
                  {(!!e.discover || !!e.text) && (
                    <Txt v="small" color={C.textDim} numberOfLines={1}>
                      {e.discover ? t.discoverFrom : `“${e.text}”`}
                    </Txt>
                  )}
                </View>
                {saved && <Feather name="heart" size={14} color={HEART} />}
                <View style={styles.thumb}>
                  <Garment type={hero.type} color={hero.color_hex} pattern={hero.pattern} size={38} />
                </View>
              </Pressable>
            );
          })}
          {sel.selecting && sel.picked.length > 0 && (
            <Button
              label={fmt(t.deleteSelected, { n: sel.picked.length })}
              icon="trash-2"
              kind="ghost"
              danger
              onPress={() => confirmDelete(sel.picked, t, sel.stop)}
              style={{ marginTop: S.lg }}
            />
          )}
        </View>
      ) : (
        <View>
          {report.readings === 0 ? (
            <View style={styles.section}>
              <Txt v="h3">{t.monthSummary}</Txt>
              <Txt v="small" color={C.muted} style={{ marginTop: S.sm }}>
                {entries.length ? t.monthEmpty : t.journalEmpty}
              </Txt>
            </View>
          ) : (
            <>
              {/* the month's light: every feeling of the month drawn as ribbons */}
              <View style={styles.monthLight}>
                <MoodLight moods={lightMoods} seed={seedOf(`m${month.start}`)} horizon={0.62} height={150} radius={R.panel} />
                <Txt v="tiny" color={C.nightMuted} style={styles.lightCaption}>
                  {fmt(t.monthLight, { month: monthName.charAt(0).toLocaleUpperCase(locale) + monthName.slice(1) })}
                </Txt>
              </View>
              <View style={styles.figs} accessible accessibilityLabel={`${t.mostFrequent}: ${report.top ? t.emotion[report.top] : '—'}. ${t.moodEntries}: ${report.readings}. ${t.daysCount}: ${report.days}`}>
                <View style={[styles.fig, { flex: 1.5 }]}>
                  <Txt v="h2" numberOfLines={1} maxFontSizeMultiplier={TILE_SCALE}>
                    {report.top ? t.emotion[report.top] : '—'}
                  </Txt>
                  <Txt v="tiny" color={C.muted}>
                    {t.mostFrequent}
                  </Txt>
                </View>
                <View style={[styles.fig, styles.figRule]}>
                  <Txt v="h2">{report.readings}</Txt>
                  <Txt v="tiny" color={C.muted}>
                    {t.moodEntries}
                  </Txt>
                </View>
                <View style={[styles.fig, styles.figRule]}>
                  <Txt v="h2">{report.days}</Txt>
                  <Txt v="tiny" color={C.muted}>
                    {t.daysCount}
                  </Txt>
                </View>
              </View>
              <Txt v="tiny" color={C.muted} style={{ marginTop: S.md }}>
                {t.calendarHint}
              </Txt>
            </>
          )}
          <Pressable
            accessibilityRole="button"
            onPress={() => router.push({ pathname: '/report', params: { m: String(monthOff) } })}
            style={({ pressed }) => [styles.reportRow, pressed && { opacity: 0.7 }]}>
            <Txt v="title" style={{ flex: 1 }}>
              {t.reportOpen}
            </Txt>
            <Feather name="chevron-right" size={22} color={C.muted} />
          </Pressable>
        </View>
      )}
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    monthHead: { flexDirection: 'row', alignItems: 'center', marginTop: S.xl, marginBottom: S.sm, marginRight: -10 },
    calRow: { flexDirection: 'row', gap: 4, marginTop: 6 },
    wd: { flex: 1, textAlign: 'center' },
    cellWrap: { flex: 1, aspectRatio: 1, borderRadius: R.pill, padding: 3, borderWidth: 2, borderColor: 'transparent' },
    cellToday: { borderColor: C.accent },
    cellPicked: { borderColor: C.ink },
    cell: { flex: 1, borderRadius: R.pill, alignItems: 'center', justifyContent: 'center' },
    cellLit: { shadowOpacity: 0.55, shadowRadius: 10, shadowOffset: { width: 0, height: 0 }, borderTopWidth: 1, borderTopColor: C.capHi },
    // an outfit from Discover they'd wear that day: no feeling, so no colour
    cellPlain: { borderWidth: 1, borderColor: C.muted },
    noMood: { width: 40, height: 52, borderRadius: 6, borderWidth: 1, borderColor: C.rule, alignItems: 'center', justifyContent: 'center' },
    dayNum: { fontVariant: ['tabular-nums'] },
    dots: { position: 'absolute', bottom: 4, flexDirection: 'row', gap: 3 },
    dot: { width: 4, height: 4, borderRadius: 2 },
    section: { marginTop: S.xl, paddingTop: S.lg, borderTopWidth: 1, borderTopColor: C.rule },
    dayHead: { flexDirection: 'row', alignItems: 'center', gap: S.xs },
    monthLight: { marginTop: S.xl, borderRadius: R.panel, ...lit(C), borderTopWidth: 0 },
    lightCaption: { position: 'absolute', left: S.lg, bottom: S.md },
    figs: { flexDirection: 'row', marginTop: S.lg },
    fig: { flex: 1, minWidth: 0, gap: 2, paddingRight: S.md },
    figRule: { borderLeftWidth: 1, borderLeftColor: C.rule, paddingLeft: S.md },
    reportRow: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: S.md,
      marginTop: S.lg,
      minHeight: 60,
      borderTopWidth: 1,
      borderTopColor: C.rule,
    },
    row: { flexDirection: 'row', alignItems: 'center', gap: S.md, paddingVertical: 12, borderBottomWidth: 1, borderBottomColor: C.rule },
    thumb: { width: 50, height: 50, borderRadius: R.board, backgroundColor: C.board, alignItems: 'center', justifyContent: 'center' },
  }),
);
