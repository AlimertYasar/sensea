import Feather from '@expo/vector-icons/Feather';
import { router } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { Garment } from '@/components/garments';
import { MoodSwatch } from '@/components/MoodSwatch';
import { Screen, Segmented, tap, TopBar, Txt } from '@/components/ui';
import { EMOTION_COLOR } from '@/lib/catalog';
import { useLocale, useT } from '@/lib/i18n';
import { summarizeWeek } from '@/lib/insights';
import { track } from '@/lib/monitoring';
import { FAMILY_SWATCH } from '@/lib/prefs';
import { useStore } from '@/lib/store';
import { F, R, S, makeStyles, readableOn, useColors } from '@/lib/theme';
import type { Entry } from '@/lib/types';

const DAY = 86400000;
const dayKey = (ts: number) => {
  const d = new Date(ts);
  return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
};

export default function Journal() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const lc = locale === 'tr' ? 'tr-TR' : 'en-GB';
  const entries = useStore((s) => s.entries);
  const [filter, setFilter] = useState<'all' | 'fav'>('all');
  const [weekOff, setWeekOff] = useState(0);
  const [weekOpen, setWeekOpen] = useState(false);
  const [monthOff, setMonthOff] = useState(0);
  const pct = (v: number) => (locale === 'tr' ? `%${Math.round(v * 100)}` : `${Math.round(v * 100)}%`);

  useEffect(() => {
    track('weekly_view');
  }, []);

  // newest reading of each day
  const byDay = useMemo(() => {
    const m = new Map<string, Entry>();
    for (const e of entries) if (!m.has(dayKey(e.createdAt))) m.set(dayKey(e.createdAt), e);
    return m;
  }, [entries]);

  const week = useMemo(() => summarizeWeek(entries, weekOff), [entries, weekOff]);
  const weekDays = useMemo(
    () => Array.from({ length: 7 }, (_, i) => ({ ts: week.start + i * DAY, entry: byDay.get(dayKey(week.start + i * DAY)) })),
    [week.start, byDay],
  );

  const weekdayNames = useMemo(() => {
    const base = new Date(2024, 0, 1); // a Monday
    return Array.from({ length: 7 }, (_, i) => new Date(base.getTime() + i * DAY).toLocaleDateString(lc, { weekday: 'narrow' }));
  }, [lc]);

  // month grid, Monday-first
  const month = useMemo(() => {
    const now = new Date();
    const first = new Date(now.getFullYear(), now.getMonth() + monthOff, 1);
    const daysIn = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate();
    const lead = (first.getDay() + 6) % 7;
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const cells: ({ day: number; ts: number; entry?: Entry; today: boolean; future: boolean } | null)[] = [];
    for (let i = 0; i < lead; i++) cells.push(null);
    for (let d = 1; d <= daysIn; d++) {
      const ts = new Date(first.getFullYear(), first.getMonth(), d).getTime();
      cells.push({ day: d, ts, entry: byDay.get(dayKey(ts)), today: ts === today.getTime(), future: ts > today.getTime() });
    }
    while (cells.length % 7) cells.push(null);
    const rows = [];
    for (let i = 0; i < cells.length; i += 7) rows.push(cells.slice(i, i + 7));
    return { title: first.toLocaleDateString(lc, { month: 'long', year: 'numeric' }), rows };
  }, [monthOff, byDay, lc]);

  const list = filter === 'fav' ? entries.filter((e) => e.favorite !== null) : entries;
  const fmtDate = (ts: number) => new Date(ts).toLocaleDateString(lc, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
  const open = (e: Entry) => router.push({ pathname: '/result/[id]', params: { id: e.id } });
  // strongest feeling of the week = the day-colour seen most often (ties: the larger share)
  const top = useMemo(() => {
    const counts = new Map<string, number>();
    for (const { entry } of weekDays) if (entry) counts.set(entry.rec.dominant, (counts.get(entry.rec.dominant) ?? 0) + 1);
    const share = (k: string) => week.mix.find((m) => m.key === k)?.share ?? 0;
    const best = [...counts.keys()].sort((a, b) => counts.get(b)! - counts.get(a)! || share(b) - share(a))[0];
    return best ? week.mix.find((m) => m.key === best) ?? week.mix[0] : week.mix[0];
  }, [weekDays, week.mix]);

  return (
    <Screen>
      <TopBar />
      <View style={styles.titleRow}>
        <Txt v="h1" accessibilityRole="header" style={{ flex: 1 }}>
          {t.tabJournal}
        </Txt>
        <Pressable
          accessibilityRole="button"
          accessibilityState={{ expanded: weekOpen }}
          onPress={() => {
            tap();
            setWeekOpen(!weekOpen);
          }}
          hitSlop={8}
          style={styles.weekPick}>
          <Txt v="body">{weekOff === 0 ? t.thisWeek : t.lastWeek}</Txt>
          <Feather name={weekOpen ? 'chevron-up' : 'chevron-down'} size={18} color={C.text} />
        </Pressable>
      </View>
      {weekOpen && (
        <View style={{ marginBottom: S.md }}>
          <Segmented
            options={[
              { key: '0', label: t.thisWeek },
              { key: '1', label: t.lastWeek },
            ]}
            value={String(weekOff) as '0' | '1'}
            onChange={(k) => {
              setWeekOff(Number(k));
              setWeekOpen(false);
            }}
          />
        </View>
      )}

      <View style={styles.section}>
        <Txt v="h3">{t.weekColors}</Txt>
        <View style={styles.weekRow}>
          {weekDays.map(({ ts, entry }, i) => (
            <Pressable
              key={ts}
              disabled={!entry}
              onPress={() => entry && open(entry)}
              style={{ flex: 1, alignItems: 'center', gap: 8 }}
              accessibilityLabel={entry ? `${weekdayNames[i]} ${t.emotion[entry.rec.dominant]}` : weekdayNames[i]}>
              <View style={[styles.dayBlock, entry ? { backgroundColor: EMOTION_COLOR[entry.rec.dominant] } : styles.dayEmpty]} />
              <Txt v="tiny" color={C.textDim}>
                {weekdayNames[i]}
              </Txt>
            </Pressable>
          ))}
        </View>
      </View>

      <View style={styles.section}>
        <Txt v="h3">{t.weekSummary}</Txt>
        {week.readings === 0 ? (
          <Txt v="small" color={C.textDim} style={{ marginTop: S.sm }}>
            {t.weekEmpty}
          </Txt>
        ) : (
          <>
            <View style={styles.summary}>
              <View style={{ flex: 1.4 }}>
                <Txt v="small" color={C.textDim}>
                  {t.dominantFeeling}
                </Txt>
                <Txt v="h2" style={{ marginTop: 2 }}>
                  {top ? t.emotion[top.key] : '—'}
                </Txt>
                {top && (
                  <Txt v="body" color={C.textDim}>
                    {pct(top.share)}
                  </Txt>
                )}
              </View>
              <View style={styles.vRule} />
              <View style={{ flex: 1 }}>
                <Txt v="small" color={C.textDim}>
                  {t.readingsCount}
                </Txt>
                <Txt v="h2" style={{ marginTop: 2, fontFamily: F.display }}>
                  {week.readings}
                </Txt>
              </View>
            </View>
            <Txt v="small" color={C.textDim} style={{ marginTop: S.lg, marginBottom: S.sm }}>
              {t.weekPalette}
            </Txt>
            <View style={styles.weekPalette}>
              {(week.colors.length ? week.colors.map((f) => FAMILY_SWATCH[f]) : week.mix.slice(0, 5).map((m) => EMOTION_COLOR[m.key])).map(
                (hex, i) => (
                  <View key={`${hex}-${i}`} style={{ flex: 1, backgroundColor: hex }} />
                ),
              )}
            </View>
          </>
        )}
      </View>

      <View style={styles.section}>
        <View style={styles.monthHead}>
          <Txt v="h3" style={{ flex: 1, textTransform: 'capitalize' }}>
            {month.title}
          </Txt>
          <Pressable
            accessibilityRole="button"
            onPress={() => router.push({ pathname: '/report', params: { m: String(monthOff) } })}
            hitSlop={8}
            style={{ marginRight: S.sm }}>
            <Txt v="smallSemi" style={{ textDecorationLine: 'underline' }}>
              {t.reportLink}
            </Txt>
          </Pressable>
          <Pressable accessibilityRole="button" accessibilityLabel="‹" hitSlop={10} onPress={() => setMonthOff(monthOff - 1)} style={styles.navBtn}>
            <Feather name="chevron-left" size={22} color={C.text} />
          </Pressable>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="›"
            hitSlop={10}
            disabled={monthOff >= 0}
            onPress={() => setMonthOff(monthOff + 1)}
            style={[styles.navBtn, monthOff >= 0 && { opacity: 0.3 }]}>
            <Feather name="chevron-right" size={22} color={C.text} />
          </Pressable>
        </View>
        <View style={styles.calRow}>
          {weekdayNames.map((n, i) => (
            <Txt key={i} v="small" color={C.textDim} style={styles.wd}>
              {n}
            </Txt>
          ))}
        </View>
        {month.rows.map((row, ri) => (
          <View key={ri} style={styles.calRow}>
            {row.map((c, ci) =>
              c ? (
                <Pressable
                  key={ci}
                  disabled={!c.entry}
                  onPress={() => c.entry && open(c.entry)}
                  accessibilityLabel={c.entry ? `${c.day} ${t.emotion[c.entry.rec.dominant]}` : String(c.day)}
                  style={[
                    styles.cell,
                    c.entry ? { backgroundColor: EMOTION_COLOR[c.entry.rec.dominant] } : c.future ? styles.cellFuture : styles.cellEmpty,
                    c.today && styles.cellToday,
                  ]}>
                  <Txt v="smallSemi" color={c.entry ? readableOn(EMOTION_COLOR[c.entry.rec.dominant]) : c.future ? C.textFaint : C.textDim}>
                    {c.day}
                  </Txt>
                </Pressable>
              ) : (
                <View key={ci} style={[styles.cell, { backgroundColor: 'transparent' }]} />
              ),
            )}
          </View>
        ))}
      </View>

      <View style={{ marginTop: S.xl }}>
        <Segmented
          options={[
            { key: 'all', label: t.all },
            { key: 'fav', label: t.favorites },
          ]}
          value={filter}
          onChange={setFilter}
        />
      </View>

      {list.length === 0 ? (
        <View style={styles.empty}>
          <Feather name={filter === 'fav' ? 'heart' : 'feather'} size={22} color={C.textFaint} />
          <Txt v="body" color={C.textDim} style={{ textAlign: 'center' }}>
            {filter === 'fav' ? t.favEmpty : t.journalEmpty}
          </Txt>
        </View>
      ) : (
        <View style={{ marginTop: S.md }}>
          {list.map((e) => {
            const o = e.rec.outfits[e.favorite ?? 0] ?? e.rec.outfits[0];
            const hero = o.items.find((i) => i.slot === 'top' || i.slot === 'one_piece') ?? o.items[0];
            return (
              <Pressable key={e.id} onPress={() => open(e)} style={({ pressed }) => [styles.row, pressed && { opacity: 0.7 }]}>
                <MoodSwatch emotions={e.rec.emotions} height={56} radius={6} style={{ width: 44 }} />
                <View style={{ flex: 1 }}>
                  <Txt v="tiny" color={C.textFaint}>
                    {fmtDate(e.createdAt)}
                  </Txt>
                  <Txt v="bodySemi" numberOfLines={1}>
                    {t.emotion[e.rec.dominant]} · {o.title}
                  </Txt>
                  <Txt v="small" color={C.textDim} numberOfLines={1}>
                    “{e.text}”
                  </Txt>
                </View>
                {e.favorite !== null && <Feather name="heart" size={14} color="#E5487A" />}
                <View style={styles.thumb}>
                  <Garment type={hero.type} color={hero.color_hex} size={40} />
                </View>
              </Pressable>
            );
          })}
        </View>
      )}
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    titleRow: { flexDirection: 'row', alignItems: 'center', marginBottom: S.md },
    weekPick: { flexDirection: 'row', alignItems: 'center', gap: 6 },
    section: { paddingVertical: S.lg, borderTopWidth: 1, borderTopColor: C.line },
    weekRow: { flexDirection: 'row', gap: 6, marginTop: S.md },
    dayBlock: { width: '100%', height: 84, borderRadius: 6 },
    dayEmpty: { backgroundColor: C.surfaceHigh },
    summary: { flexDirection: 'row', gap: S.lg, marginTop: S.md },
    vRule: { width: 1, backgroundColor: C.line },
    weekPalette: { flexDirection: 'row', height: 26, borderRadius: 4, overflow: 'hidden', maxWidth: 320 },
    monthHead: { flexDirection: 'row', alignItems: 'center', marginBottom: S.sm },
    navBtn: { width: 40, height: 40, alignItems: 'center', justifyContent: 'center' },
    calRow: { flexDirection: 'row', gap: 6, marginTop: 6 },
    wd: { flex: 1, textAlign: 'center' },
    cell: { flex: 1, aspectRatio: 1, borderRadius: 6, alignItems: 'center', justifyContent: 'center' },
    cellEmpty: { backgroundColor: C.surfaceHigh },
    cellFuture: { borderWidth: 1, borderColor: C.line },
    cellToday: { borderWidth: 2, borderColor: C.text },
    empty: { alignItems: 'center', gap: S.md, paddingVertical: 48, paddingHorizontal: S.xl },
    row: { flexDirection: 'row', alignItems: 'center', gap: S.md, paddingVertical: 12, borderBottomWidth: 1, borderBottomColor: C.line },
    thumb: { width: 52, height: 52, borderRadius: R.input, backgroundColor: C.board, alignItems: 'center', justifyContent: 'center' },
  }),
);
