import Feather from '@expo/vector-icons/Feather';
import { router, useLocalSearchParams } from 'expo-router';
import * as WebBrowser from 'expo-web-browser';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Alert, Platform, Pressable, StyleSheet, View } from 'react-native';

import { Button, IconButton, Screen, Txt } from '@/components/ui';
import { API_URL, ApiError, authConfig, billingCheckout, billingPortal } from '@/lib/api';
import { useSession } from '@/lib/session';
import { useT } from '@/lib/i18n';
import { reportError, track } from '@/lib/monitoring';
import { buy, getPlans, type Plan, purchasesAvailable, restore } from '@/lib/purchases';
import { useStore } from '@/lib/store';
import { R, S, makeStyles, useColors } from '@/lib/theme';

export default function Paywall() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const { focus } = useLocalSearchParams<{ focus?: 'premium' | 'plus' }>();
  const tier = useStore((s) => s.tier);
  const [plans, setPlans] = useState<Plan[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [selected, setSelected] = useState<'premium' | 'plus'>(focus === 'plus' ? 'plus' : 'premium');

  const [webBilling, setWebBilling] = useState(false);
  const paysOnWeb = useSession((s) => !!s.account?.web_billing);

  useEffect(() => {
    track('paywall_view');
    getPlans().then(setPlans).catch(() => setPlans([]));
    if (Platform.OS === 'web') {
      authConfig()
        .then((c) => setWebBilling(c.billing))
        .catch(() => {});
    }
  }, []);

  // Website: Stripe Checkout / customer portal in the same tab
  const webCheckout = async () => {
    setBusy('web');
    track('purchase_start');
    try {
      const { url } = paysOnWeb && tier !== 'free' ? await billingPortal() : await billingCheckout(selected);
      window.location.assign(url);
    } catch (e) {
      notify(e instanceof ApiError && e.code === 'network' ? t.errNetwork : t.errGeneric);
      setBusy(null);
    }
  };

  const notify = (msg: string) => (Platform.OS === 'web' ? globalThis.alert?.(msg) : Alert.alert('Sensea', msg));

  const purchase = async (p: Plan) => {
    setBusy(p.id);
    track('purchase_start');
    try {
      if (await buy(p)) {
        track('purchase_done');
        router.back();
      }
    } catch (e) {
      reportError(e);
      notify(t.errGeneric);
    } finally {
      setBusy(null);
    }
  };

  const doRestore = async () => {
    setBusy('restore');
    try {
      const tr = await restore();
      notify(tr === 'free' ? t.restoreNone : t.restored);
    } finally {
      setBusy(null);
    }
  };

  const card = (key: 'premium' | 'plus') => {
    const on = selected === key;
    const features = key === 'plus' ? t.plusFeatures : t.premiumFeatures;
    const own = plans?.filter((p) => p.tier === key) ?? [];
    const current = tier === key;
    return (
      <Pressable
        key={key}
        accessibilityRole="radio"
        accessibilityState={{ selected: on }}
        onPress={() => setSelected(key)}
        style={[styles.card, on && styles.cardOn]}>
        <View style={styles.cardHead}>
          <View style={{ flex: 1 }}>
            <Txt v="h2">{key === 'plus' ? t.plus : t.premium}</Txt>
            <Txt v="bodySemi" style={{ marginTop: 2 }}>
              {(own.find((p) => p.period === 'month')?.price ?? (key === 'plus' ? t.plusPrice : t.premiumPrice)) + t.perMonth}
            </Txt>
          </View>
          {current && (
            <View style={styles.badge}>
              <Txt v="tiny">{t.currentPlan}</Txt>
            </View>
          )}
        </View>
        <View style={{ gap: 8, marginTop: S.md }}>
          {features.map((f) => (
            <View key={f} style={styles.feature}>
              <Feather name="check" size={16} color={C.brandSoft} style={{ marginTop: 3 }} />
              <Txt v="small" style={{ flex: 1 }}>
                {f}
              </Txt>
            </View>
          ))}
        </View>
        {on && !current && own.length > 0 && (
          <View style={{ gap: 8, marginTop: S.lg }}>
            {own.map((p) => (
              <Button
                key={p.id}
                label={`${t.subscribe}: ${p.price}${p.period === 'year' ? t.perYear : t.perMonth}`}
                onPress={() => purchase(p)}
                loading={busy === p.id}
                kind={p.period === 'year' ? 'ghost' : 'primary'}
              />
            ))}
          </View>
        )}
      </Pressable>
    );
  };

  return (
    <Screen edges={['top', 'bottom']}>
      <View style={styles.header}>
        <IconButton icon="x" label={t.close} onPress={() => (router.canGoBack() ? router.back() : router.replace('/'))} />
      </View>
      <Txt v="h1" style={{ marginTop: S.md }} accessibilityRole="header">
        {t.paywallTitle}
      </Txt>
      <Txt v="body" color={C.textDim} style={{ marginTop: 6 }}>
        {t.paywallSub}
      </Txt>

      <View style={{ gap: S.md, marginTop: S.xl }}>{(['premium', 'plus'] as const).map(card)}</View>

      {plans === null && purchasesAvailable && <ActivityIndicator color={C.text} style={{ marginTop: S.xl }} />}
      {Platform.OS === 'web' && webBilling ? (
        <>
          <Button
            label={paysOnWeb && tier !== 'free' ? t.manage : `${selected === 'plus' ? t.plus : t.premium} · ${t.webPay}`}
            onPress={webCheckout}
            loading={busy === 'web'}
            disabled={!paysOnWeb && tier === selected}
            style={{ marginTop: S.xl }}
          />
          <Txt v="tiny" color={C.textFaint} style={{ marginTop: S.md }}>
            {t.webPayNote}
          </Txt>
        </>
      ) : (
        !purchasesAvailable && (
          <Txt v="small" color={C.textDim} style={{ marginTop: S.xl }}>
            {Platform.OS === 'web' ? t.webSubsSoon : t.storeUnavailable}
          </Txt>
        )
      )}

      <Txt v="small" color={C.textDim} style={{ marginTop: S.xl }}>
        {t.renewNote}
      </Txt>
      <Button label={t.restore} kind="ghost" onPress={doRestore} loading={busy === 'restore'} style={{ marginTop: S.lg }} />
      <Txt v="tiny" color={C.textFaint} style={{ marginTop: S.lg }}>
        {t.legal}
      </Txt>
      <View style={styles.links}>
        <Pressable accessibilityRole="link" onPress={() => WebBrowser.openBrowserAsync(`${API_URL}/terms`)}>
          <Txt v="tiny" color={C.textDim} style={styles.link}>
            {t.terms}
          </Txt>
        </Pressable>
        <Pressable accessibilityRole="link" onPress={() => WebBrowser.openBrowserAsync(`${API_URL}/privacy`)}>
          <Txt v="tiny" color={C.textDim} style={styles.link}>
            {t.privacy}
          </Txt>
        </Pressable>
      </View>
    </Screen>
  );
}

const useStyles = makeStyles((C) => StyleSheet.create({
  header: { flexDirection: 'row', justifyContent: 'flex-end', marginTop: S.sm, marginBottom: S.md },
  card: { padding: S.lg, borderRadius: R.card, backgroundColor: C.surface, borderWidth: 2, borderColor: C.surface },
  cardOn: { borderColor: C.brandSoft },
  cardHead: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  badge: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: R.chip, backgroundColor: C.surfaceHigh },
  feature: { flexDirection: 'row', gap: 10 },
  links: { flexDirection: 'row', gap: S.xl, marginTop: S.md, marginBottom: S.lg },
  link: { textDecorationLine: 'underline' },
}));
