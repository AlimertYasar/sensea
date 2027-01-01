import { Image } from 'expo-image';
import { router } from 'expo-router';
import { useEffect, useMemo } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';

import { Button, Screen, TopBar, Txt, useLargeText } from '@/components/ui';
import { useWardrobeOpen } from '@/lib/access';
import { capsulePlan, type Look } from '@/lib/capsule';
import { fmt, useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { useStore } from '@/lib/store';
import { R, S, makeStyles, rimOf, useColors, T } from '@/lib/theme';
import type { WardrobeItem } from '@/lib/types';

/** Premium Plus: how far the wardrobe goes, sample looks, and the basic that would add the most. */
export default function Capsule() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const items = useStore((s) => s.wardrobe);
  const open = useWardrobeOpen();
  const plan = useMemo(() => capsulePlan(items), [items]);

  useEffect(() => {
    track('capsule_view');
  }, []);

  if (!open) {
    return (
      <Screen>
        <TopBar title={t.capsuleTitle} />
        <Txt v="body" color={C.textDim} style={{ marginTop: S.xl }}>
          {t.modeLockedPlus}
        </Txt>
        <Button label={t.upgrade} onPress={() => router.push('/paywall')} style={{ marginTop: S.lg }} />
      </Screen>
    );
  }

  const days = Math.min(plan.total, 30);
  return (
    <Screen>
      <TopBar title={t.capsuleTitle} />
      <View style={styles.hero}>
        <Txt style={styles.big}>{plan.total}</Txt>
        <Txt v="bodySemi">{t.capsuleCount}</Txt>
        <Txt v="small" color={C.textDim} style={{ marginTop: 4 }}>
          {plan.total >= 30 ? t.capsuleMonth : plan.total > 0 ? fmt(t.capsuleDays, { n: days }) : t.capsuleNone}
        </Txt>
      </View>

      {plan.looks.length > 0 && (
        <View style={styles.block}>
          <Txt v="h3">{t.capsuleLooks}</Txt>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.md, paddingTop: S.md }}>
            {plan.looks.map((l, i) => (
              <LookCard key={i} look={l} n={i + 1} />
            ))}
          </ScrollView>
        </View>
      )}

      {plan.suggestions.length > 0 && (
        <View style={styles.block}>
          <Txt v="h3">{t.capsuleBuy}</Txt>
          <Txt v="small" color={C.textDim} style={{ marginTop: 4, marginBottom: S.sm }}>
            {t.capsuleBuyHint}
          </Txt>
          {plan.suggestions.map((s) => (
            <View key={s.key} style={styles.sug}>
              <View style={[styles.swatch, { backgroundColor: s.hex }, rimOf(C, s.hex)]} />
              <Txt v="body" style={{ flex: 1 }}>
                {t.basics[s.key]}
              </Txt>
              <Txt v="bodySemi">{fmt(t.capsuleAdds, { n: s.adds })}</Txt>
            </View>
          ))}
        </View>
      )}

      <Txt v="tiny" color={C.textFaint} style={{ marginTop: S.xl }}>
        {t.capsuleNote}
      </Txt>
    </Screen>
  );
}

function LookCard({ look, n }: { look: Look; n: number }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const large = useLargeText();
  const parts = [look.outer, look.top, look.bottom, look.shoes].filter(Boolean) as WardrobeItem[];
  return (
    <View style={styles.look}>
      <Txt v="tiny" color={C.textFaint}>
        {fmt(t.capsuleLookN, { n })}
      </Txt>
      <View style={styles.lookGrid}>
        {parts.map((p) => (
          <Image key={p.id} source={{ uri: p.cutoutUri ?? p.photoUri }} style={styles.lookImg} contentFit={p.cutoutUri ? 'contain' : 'cover'} />
        ))}
      </View>
      {parts.map((p) => (
        <Txt key={p.id} v="tiny" numberOfLines={large ? 2 : 1}>
          {p.name}
        </Txt>
      ))}
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    hero: { marginTop: S.md, padding: S.xl, borderRadius: R.card, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line },
    big: { ...T.display, color: C.text },
    block: { marginTop: S.xl, paddingTop: S.xl, borderTopWidth: 1, borderTopColor: C.line },
    sug: { flexDirection: 'row', alignItems: 'center', gap: S.md, paddingVertical: S.md, borderBottomWidth: 1, borderBottomColor: C.line },
    swatch: { width: 32, height: 32, borderRadius: 8 },
    look: { width: 150, padding: S.sm, borderRadius: R.card, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface, gap: 3 },
    lookGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: 4, marginVertical: 4 },
    lookImg: { width: 63, height: 63, borderRadius: 8, backgroundColor: C.bg },
  }),
);
