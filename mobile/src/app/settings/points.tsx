import { router, useFocusEffect } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, AppState, Pressable, StyleSheet, View } from 'react-native';

import { InviteBand } from '@/components/InviteBand';
import { PointsScreen } from '@/components/PointsHero';
import { Group, Row } from '@/components/settings';
import { Button, tap, Toggle, Txt } from '@/components/ui';
import { VerifyEmail } from '@/components/VerifyEmail';
import { ApiError, calmPoints } from '@/lib/api';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { openTab } from '@/lib/openTab';
import { perPoint, signed, taskReward, taskTitle, whyOf, type PointsView, type Step, type Task } from '@/lib/points';
import { collectPoints, readPoints, usePoints } from '@/lib/pointsStore';
import { buyPack, getPacks, type Pack } from '@/lib/purchases';
import { useSession } from '@/lib/session';
import { R, S, makeStyles, mix, useColors } from '@/lib/theme';

/** The balance, this week's task, and how points come and go. The server works all of it out. */
export default function Points() {
  const C = useColors();
  const t = useT();
  const { view, failed } = usePoints();
  const [verify, setVerify] = useState(false);
  const email = useSession((s) => s.account?.email);

  useFocusEffect(
    useCallback(() => {
      void readPoints();
      const back = AppState.addEventListener('change', (s) => {
        if (s === 'active') void readPoints();
      });
      return () => back.remove();
    }, []),
  );
  useEffect(() => track('points_view'), []);

  const waits = !!view && view.waiting > 0;
  return (
    <PointsScreen view={view}>
      {!view ? (
        <View style={{ alignItems: 'center', paddingVertical: 48, gap: S.lg }}>
          {failed ? (
            <>
              <Txt v="body" color={C.muted} style={{ textAlign: 'center' }}>
                {t.errNetwork}
              </Txt>
              <Button label={t.discoverRetry} kind="ghost" onPress={() => void readPoints()} />
            </>
          ) : (
            <ActivityIndicator color={C.muted} />
          )}
        </View>
      ) : (
        <>
          {view.first_steps ? <FirstSteps steps={view.first_steps.steps} points={view.first_steps.points} /> : view.task && <TaskPanel task={view.task} calm={view.calm} easyDays={view.calm_days} />}
          {waits && (
            <View style={{ marginTop: S.md }}>
              <Txt v="small" color={C.ink2} testID="points-waiting">
                {fmt(view.proven ? t.pointsWaitFull : t.pointsWaitMail, { n: view.waiting })}
              </Txt>
              {!view.proven && !!email && <Row label={t.verifyMail} onPress={() => setVerify(true)} />}
            </View>
          )}
          {view.on && <InviteBand offer={view.invite_offer} points />}
          <Packs view={view} />
          <How view={view} />
          <Moves view={view} />
        </>
      )}
      {verify && (
        <VerifyEmail
          title={t.verifyMail}
          onClose={() => {
            setVerify(false);
            void readPoints();
          }}
        />
      )}
    </PointsScreen>
  );
}

function TaskPanel({ task, calm, easyDays }: { task: Task; calm: boolean; easyDays: number }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const [easy, setEasy] = useState(calm);
  const title = fmt(...taskTitle(t, task));
  const change = (on: boolean) => {
    setEasy(on);
    calmPoints(on).catch(() => setEasy(!on));
  };
  return (
    <View style={styles.panel} testID="points-task">
      <View style={styles.split}>
        <Txt v="small" color={C.muted} style={{ flex: 1 }}>
          {t.taskHead}
        </Txt>
        {!task.done && (
          <Txt v="small" color={C.muted}>
            {task.days_left > 1 ? fmt(t.taskLeft, { n: task.days_left }) : t.taskToday}
          </Txt>
        )}
      </View>
      <Txt v="bodySemi" accessibilityRole="header" style={styles.title}>
        {title}
      </Txt>
      <View
        style={styles.days}
        accessible
        accessibilityRole="progressbar"
        accessibilityLabel={title}
        accessibilityValue={{ min: 0, max: task.need, now: task.days, text: fmt(t.taskProgress, { n: task.days, m: task.need }) }}
        aria-valuemin={0}
        aria-valuemax={task.need}
        aria-valuenow={task.days}
        aria-valuetext={fmt(t.taskProgress, { n: task.days, m: task.need })}>
        {Array.from({ length: task.need }, (_, i) => (
          <View key={i} style={[styles.day, i < task.days && { backgroundColor: C.accent }]} />
        ))}
      </View>
      <Txt v="small" style={{ marginTop: 12 }}>
        {fmt(...taskReward(t, task))}
      </Txt>
      {task.bonus > 0 && (
        <Txt v="small" color={C.muted} style={{ marginTop: 2 }}>
          {fmt(t.taskBonus, { n: task.bonus })}
        </Txt>
      )}
      {/* only for somebody whose weeks have become longer */}
      {(task.hard || calm) && (
        <View style={styles.calm}>
          <View style={{ flex: 1 }}>
            <Txt v="small">{fmt(t.taskCalm, { n: easyDays })}</Txt>
            <Txt v="tiny" color={C.muted}>
              {t.taskCalmHint}
            </Txt>
          </View>
          <Toggle value={easy} onChange={change} label={fmt(t.taskCalm, { n: easyDays })} />
        </View>
      )}
    </View>
  );
}

function FirstSteps({ steps, points }: { steps: Step[]; points: number }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const go: Record<Step['key'], () => void> = {
    profile: () => router.push('/settings/style'),
    outfit: () => openTab('/?focus=1'),
    piece: () => router.push('/wardrobe/add'),
  };
  return (
    <View style={[styles.panel, { paddingBottom: 6 }]} testID="points-steps">
      <Txt v="small" color={C.muted}>
        {t.stepsHead}
      </Txt>
      <Txt v="bodySemi" accessibilityRole="header" style={{ marginTop: 4, marginBottom: 8 }}>
        {points > 1 ? t.stepsTitle : t.stepsTitleOne}
      </Txt>
      {steps.map((s) => (
        <Pressable
          key={s.key}
          accessibilityRole="button"
          accessibilityLabel={`${t.steps[s.key]}, ${s.done ? t.done : t.onePoint}`}
          disabled={s.done}
          onPress={() => {
            tap();
            go[s.key]();
          }}
          style={({ pressed }) => [styles.step, pressed && { opacity: 0.6 }]}>
          <Txt v="body" color={s.done ? C.muted : C.ink} style={{ flex: 1 }}>
            {t.steps[s.key]}
          </Txt>
          <Txt v="small" color={C.muted}>
            {s.done ? t.done : points > 1 ? t.onePoint : ''}
          </Txt>
        </Pressable>
      ))}
    </View>
  );
}

function Packs({ view }: { view: PointsView }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const [packs, setPacks] = useState<Pack[]>([]);
  const [picked, setPicked] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null);
  const open = view.packs.map((p) => `${p.id}:${p.points}`).join();
  const here = useRef(true);
  useEffect(() => {
    here.current = true;
    return () => {
      here.current = false;
    };
  }, []);

  useEffect(() => {
    let live = true;
    const list = open ? open.split(',').map((p) => ({ id: p.split(':')[0], points: Number(p.split(':')[1]) })) : [];
    void getPacks(list).then((p) => live && setPacks(p));
    return () => {
      live = false;
    };
  }, [open]);

  if (!packs.length) return null;
  const pack = packs.find((p) => p.id === picked) ?? packs[0];
  const purchase = async () => {
    setBusy(true);
    setNote(null);
    try {
      if ((await buyPack(pack)) !== 'done') return;
      track('points_pack');
      let added = await collectPoints().catch(() => 0);
      if (!added) {
        await new Promise((ok) => setTimeout(ok, 2500)); // the store can take a moment to reach RevenueCat
        added = await collectPoints().catch(() => 0);
      }
      if (here.current) setNote({ ok: true, text: added ? fmt(t.pointsAdded, { n: added }) : t.pointsPending });
    } catch (e) {
      if (here.current) setNote({ ok: false, text: e instanceof ApiError && e.code === 'network' ? t.errNetwork : t.pointsBuyFailed });
    } finally {
      if (here.current) setBusy(false);
    }
  };
  return (
    <View testID="points-packs">
      <Txt v="h2" accessibilityRole="header" style={styles.head}>
        {t.pointsBuy}
      </Txt>
      <View accessibilityRole="radiogroup" accessibilityLabel={t.pointsBuy}>
        {packs.map((p, i) => {
          const on = p.id === pack.id;
          const each = perPoint(p.priceString, p.price, p.points);
          return (
            <Pressable
              key={p.id}
              testID={`pack-${p.points}`}
              accessibilityRole="radio"
              accessibilityState={{ checked: on, disabled: busy }}
              aria-checked={on}
              accessibilityLabel={[fmt(t.nPoints, { n: p.points }), p.priceString, each && fmt(t.pointsEach, { price: each })].filter(Boolean).join(', ')}
              disabled={busy}
              onPress={() => {
                tap();
                setPicked(p.id);
              }}
              style={({ pressed }) => [styles.pack, i > 0 && styles.between, pressed && { opacity: 0.7 }]}>
              <View style={[styles.ring, on && { borderColor: C.accent }]}>{on && <View style={styles.dot} />}</View>
              <View style={{ flex: 1, minWidth: 0 }}>
                <Txt v="bodySemi">{fmt(t.nPoints, { n: p.points })}</Txt>
                {each && (
                  <Txt v="small" color={C.muted}>
                    {fmt(t.pointsEach, { price: each })}
                  </Txt>
                )}
              </View>
              <Txt v="body" style={styles.number}>
                {p.priceString}
              </Txt>
            </Pressable>
          );
        })}
      </View>
      <Button
        label={fmt(t.pointsBuyCta, { n: pack.points, price: pack.priceString })}
        onPress={() => void purchase()}
        loading={busy}
        style={{ marginTop: 12 }}
        testID="points-buy"
      />
      <Txt v="small" color={note && !note.ok ? C.danger : C.muted} style={{ textAlign: 'center', marginTop: 10 }} accessibilityLiveRegion="polite">
        {note?.text ?? t.pointsKept}
      </Txt>
    </View>
  );
}

function How({ view }: { view: PointsView }) {
  const styles = useStyles();
  const t = useT();
  const lines = [fmt(t.pointsHowWorth, { m: view.studio_per_point }), t.pointsHowOrder, fmt(t.pointsHowCap, { n: view.cap })];
  return (
    <View>
      <Txt v="h2" accessibilityRole="header" style={[styles.head, { marginBottom: 8 }]}>
        {t.pointsHow}
      </Txt>
      {lines.map((l, i) => (
        <Txt key={l} v="body" style={[styles.how, i > 0 && styles.between]}>
          {l}
        </Txt>
      ))}
    </View>
  );
}

function Moves({ view }: { view: PointsView }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  if (!view.history.length) return null;
  const day = (at: number) => new Date(at * 1000).toLocaleDateString(locale === 'tr' ? 'tr-TR' : 'en-GB', { day: 'numeric', month: 'long' });
  return (
    <Group title={t.pointsMoves} style={{ marginTop: 36 }}>
      {view.history.map((m, i) => {
        const why = whyOf(m.why);
        return (
          <View key={`${m.at}:${i}`} style={styles.move}>
            <View style={{ flex: 1, minWidth: 0 }}>
              <Txt v="body">{why ? t.moves[why] : t.moveOther}</Txt>
              <Txt v="small" color={C.muted}>
                {day(m.at)}
              </Txt>
            </View>
            <Txt v="bodySemi" style={styles.number}>
              {signed(m.n)}
            </Txt>
          </View>
        );
      })}
    </Group>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    panel: {
      marginTop: S.sm,
      borderRadius: R.panel,
      backgroundColor: C.scheme === 'light' ? mix(C.paper2, C.paper3, 0.3) : C.paper3,
      paddingTop: 16,
      paddingHorizontal: 18,
      paddingBottom: 18,
    },
    split: { flexDirection: 'row', gap: S.md },
    title: { marginTop: 4, marginBottom: 14 },
    days: { flexDirection: 'row', gap: 6 },
    day: { flex: 1, height: 4, borderRadius: 2, backgroundColor: mix(C.rule, C.outline, 0.4) },
    calm: { flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: 14, paddingTop: 10, borderTopWidth: 1, borderTopColor: C.rule },
    step: { flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 52, paddingVertical: 6, borderTopWidth: 1, borderTopColor: C.rule },
    head: { marginTop: 36, marginBottom: 6 },
    pack: { flexDirection: 'row', alignItems: 'center', gap: 14, minHeight: 60, paddingVertical: 8 },
    between: { borderTopWidth: 1, borderTopColor: C.rule },
    ring: { width: 22, height: 22, borderRadius: 11, borderWidth: 2, borderColor: C.muted, alignItems: 'center', justifyContent: 'center' },
    dot: { width: 10, height: 10, borderRadius: 5, backgroundColor: C.accent },
    number: { fontVariant: ['tabular-nums'] },
    how: { paddingVertical: 14 },
    move: { flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 60, paddingVertical: 8 },
  }),
);
