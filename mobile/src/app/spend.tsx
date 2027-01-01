// Asked before a point is spent (lib/spend.ts opens it and waits): a see-through page and not a Modal, so that any screen can
// wait for the answer. Without points it shows, calmly, how to get one.
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Keyboard, ScrollView, StyleSheet, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';

import { Group, Row } from '@/components/settings';
import { Button, SheetCard, Txt } from '@/components/ui';
import { getMe } from '@/lib/api';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { goBack } from '@/lib/openTab';
import { MAX_LIGHTS, taskReward, taskTitle, type PointsView } from '@/lib/points';
import { readPoints, usePoints } from '@/lib/pointsStore';
import { getPacks } from '@/lib/purchases';
import { onDay, type Me } from '@/lib/rights';
import { spendClosed, type Spend } from '@/lib/spend';
import { useStore } from '@/lib/store';
import { S, makeStyles, useColors } from '@/lib/theme';

export default function SpendPoint() {
  const C = useColors();
  const t = useT();
  const locale = useLocale();
  const what: Spend = useLocalSearchParams<{ what?: string }>().what === 'studio' ? 'studio' : 'image';
  const installId = useStore((s) => s.installId);
  const pointsOn = useStore((s) => s.pointsOn);
  const failed = usePoints((s) => s.failed);
  const [view, setView] = useState<PointsView | null>(null);
  const [me, setMe] = useState<Me | null>(null);
  const [ready, setReady] = useState(false);
  const yes = useRef(false);

  useEffect(() => {
    let live = true;
    Keyboard.dismiss();
    void Promise.all([readPoints(), getMe(installId).catch(() => null)]).then(([p, m]) => {
      if (!live) return;
      setView(p);
      setMe(m);
      setReady(true);
    });
    return () => {
      live = false;
      spendClosed(yes.current);
    };
  }, [installId]);

  const close = () => goBack();
  const go = (to: string) => router.replace(to as never);
  const m = view?.studio_per_point ?? 3;
  const has = !!view && view.total > 0;
  const free = me?.tier === 'free';
  const title = !ready
    ? t.pointsTitle
    : !has
      ? t.earnTitle
      : free
        ? pointsOn || what === 'studio'
          ? fmt(t.spendTitleFree[what], { m })
          : t.spendTitleWeek
        : t.spendTitle[what];
  // the day is only said when the store is sure of it
  const renews = !free && me?.renews_at ? fmt(t.spendRenews, { day: onDay(me.renews_at * 1000, locale) }) : null;

  return (
    <SheetCard page title={title} onClose={close}>
      {!ready || !view ? (
        <View style={{ minHeight: 160, alignItems: 'center', justifyContent: 'center', gap: S.lg }}>
          {ready && failed ? (
            <Txt v="body" color={C.muted}>
              {t.errNetwork}
            </Txt>
          ) : (
            <ActivityIndicator color={C.muted} />
          )}
        </View>
      ) : has ? (
        <ScrollView style={{ flexShrink: 1, flexGrow: 0 }} showsVerticalScrollIndicator={false}>
          {(!free || what === 'studio') && (
            <Txt v="body" color={C.muted}>
              {[free ? null : (renews ?? t.spendGoOn), what === 'studio' ? fmt(t.spendStudio, { m }) : null].filter(Boolean).join(' ')}
            </Txt>
          )}
          <Lights total={view.total} />
          <Balance total={view.total} />
        </ScrollView>
      ) : (
        <ScrollView style={{ flexShrink: 1, flexGrow: 0 }} showsVerticalScrollIndicator={false}>
          <Txt v="body" color={C.muted}>
            {fmt(t.earnBody[what], { m })}
          </Txt>
          <Ways view={view} free={free} go={go} />
        </ScrollView>
      )}
      {has && (
        <Button
          label={what === 'studio' ? fmt(t.studioCta, { m }) : t.spendCta}
          onPress={() => {
            yes.current = true;
            close();
          }}
          style={{ marginTop: S.lg }}
          testID="spend-yes"
        />
      )}
      <Button label={t.spendLater} kind="ghost" onPress={close} style={{ marginTop: S.sm }} testID="spend-no" />
    </SheetCard>
  );
}

function Balance({ total }: { total: number }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  return (
    <View style={styles.balance}>
      <Txt v="small" color={C.muted}>
        {fmt(t.pointsHave, { n: total })}
      </Txt>
      <Txt v="small" color={C.muted}>
        {fmt(t.spendAfter, { n: total - 1 })}
      </Txt>
    </View>
  );
}

/** What can bring a point, each leading to its page. */
function Ways({ view, free, go }: { view: PointsView; free: boolean; go: (to: string) => void }) {
  const t = useT();
  const [from, setFrom] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    void getPacks(view.packs).then((p) => live && setFrom(p[0]?.priceString ?? null));
    return () => {
      live = false;
    };
  }, [view.packs]);
  const step = view.first_steps?.steps.find((s) => !s.done);
  const task = view.task && !view.task.done && view.task.weeks > 0 ? view.task : null;
  const offer = view.on && view.invite_offer;
  return (
    <Group style={{ marginTop: S.sm }}>
      {step && view.first_steps!.points > 0 && <Row key="step" label={t.steps[step.key]} hint={t.onePoint} onPress={() => go('/settings/points')} />}
      {task && <Row key="task" label={fmt(...taskTitle(t, task))} hint={fmt(...taskReward(t, task))} onPress={() => go('/settings/points')} />}
      {offer && <Row key="invite" label={t.inviteBand} hint={t.inviteBandPoint} onPress={() => go('/settings/invite')} />}
      {from && <Row key="buy" label={t.pointsBuy} hint={fmt(t.earnBuyHint, { price: from })} onPress={() => go('/settings/points')} />}
      {free && <Row key="plans" label={t.earnPlans} hint={t.earnPlansHint} onPress={() => go('/paywall')} />}
    </Group>
  );
}

const W = 350;
const H = 56;
const GOLD = { light: '#C98F2B', dark: '#FFC93C' };
/** One thin line for each point; the one about to be spent is faint. */
function Lights({ total }: { total: number }) {
  const C = useColors();
  const n = Math.min(total, MAX_LIGHTS);
  return (
    <View style={{ marginTop: 20, marginBottom: 8 }} aria-hidden importantForAccessibility="no-hide-descendants">
      <Svg width="100%" height={H} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" fill="none">
        {Array.from({ length: n }, (_, i) => {
          const y = n === 1 ? H / 2 : 14 + (i * (H - 28)) / (n - 1);
          const bend = 9 + (i % 3) * 4;
          const d = `M0 ${y}C${60 + i * 9} ${y - bend} ${130 - i * 4} ${y + bend} ${190 + i * 6} ${y - 2}S${300 - i * 5} ${y - bend} ${W} ${y + 3}`;
          return <Path key={i} d={d} stroke={GOLD[C.scheme]} strokeWidth={1.8} strokeLinecap="round" opacity={i === n - 1 ? 0.3 : 1} />;
        })}
      </Svg>
    </View>
  );
}

const useStyles = makeStyles(() =>
  StyleSheet.create({
    balance: { flexDirection: 'row', justifyContent: 'space-between', gap: S.md },
  }),
);
