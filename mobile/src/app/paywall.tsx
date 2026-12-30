import Feather from '@expo/vector-icons/Feather';
import { useLocalSearchParams } from 'expo-router';
import * as WebBrowser from 'expo-web-browser';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Alert, Platform, Pressable, StyleSheet, View } from 'react-native';

import { AiNeeded } from '@/components/AiNeeded';
import { InviteOffer } from '@/components/InviteOffer';
import { Button, IconButton, Screen, Txt } from '@/components/ui';
import { API_URL, ApiError, authConfig, billingCheckout, billingPortal } from '@/lib/api';
import { useSession } from '@/lib/session';
import { reportError, track } from '@/lib/monitoring';
import { fmt, useT } from '@/lib/i18n';
import { buy, buyTrial, getPlans, getTrialOffer, type Plan, purchasesAvailable, restore } from '@/lib/purchases';
import { goBack } from '@/lib/openTab';
import { useStore } from '@/lib/store';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import { type TrialOffer, TRIAL_DAYS, weekKey } from '@/lib/trialOffer';

// Local UI checks only: the web build has no store, so EXPO_PUBLIC_FAKE_TRIAL=1 shows a sample offer there.
const FAKE_TRIAL: TrialOffer | null =
  Platform.OS === 'web' && process.env.EXPO_PUBLIC_FAKE_TRIAL === '1'
    ? { packageId: '$rc_monthly', productId: 'sensea_premium_monthly', optionId: null, price: '149,99 TL', days: TRIAL_DAYS }
    : null;

export default function Paywall() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const { focus, offer, images } = useLocalSearchParams<{ focus?: 'premium' | 'plus'; offer?: 'trial'; images?: 'out' }>();
  const tier = useStore((s) => s.tier);
  const [plans, setPlans] = useState<Plan[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [selected, setSelected] = useState<'premium' | 'plus'>(focus === 'plus' ? 'plus' : 'premium');

  const [webBilling, setWebBilling] = useState(false);
  const paysOnWeb = useSession((s) => !!s.account?.web_billing);
  // undefined while checking; null = no eligible trial, so the normal paywall shows
  const [trial, setTrial] = useState<TrialOffer | null | undefined>(offer === 'trial' && tier === 'free' ? undefined : null);
  const setProfile = useStore((s) => s.setProfile);

  useEffect(() => {
    if (trial !== undefined) return;
    (FAKE_TRIAL ? Promise.resolve(FAKE_TRIAL) : purchasesAvailable ? getTrialOffer() : Promise.resolve(null))
      .then((o) => {
        setTrial(o);
        if (o) {
          track('trial_offer_view');
          setProfile({ trialOfferWeek: weekKey() });
        }
      })
      .catch(() => setTrial(null));
  }, [trial, setProfile]);

  // the normal paywall counts a view whenever it is what the user sees (also after "See all plans")
  useEffect(() => {
    if (trial === null) track('paywall_view');
  }, [trial]);

  useEffect(() => {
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
      notify(e instanceof ApiError && e.code === 'network' ? t.errNetwork : t.storeError);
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
        close();
      }
    } catch (e) {
      reportError(e);
      notify(t.storeError);
    } finally {
      setBusy(null);
    }
  };

  const startTrial = async (o: TrialOffer) => {
    setBusy('trial');
    track('trial_offer_select');
    track('trial_purchase_start');
    try {
      const r = await buyTrial(o);
      track(r === 'done' ? 'trial_purchase_done' : 'trial_purchase_cancel');
      if (r === 'done') close();
    } catch (e) {
      track('trial_purchase_fail');
      reportError(e);
      notify(t.storeError);
    } finally {
      setBusy(null);
    }
  };

  const doRestore = async () => {
    setBusy('restore');
    try {
      const tr = await restore();
      notify(tr === 'free' ? t.restoreNone : t.restored);
    } catch (e) {
      reportError(e);
      notify(t.storeError);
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
        accessibilityState={{ checked: on }}
        aria-checked={on}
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

  const close = () => goBack();

  if (trial === undefined) {
    return (
      <Screen edges={['top', 'bottom']}>
        <View style={styles.header}>
          <IconButton icon="x" label={t.close} onPress={close} />
        </View>
        <ActivityIndicator color={C.text} style={{ marginTop: S.xxl }} />
      </Screen>
    );
  }

  if (trial) {
    return (
      <Screen edges={['top', 'bottom']}>
        <View style={styles.header}>
          <IconButton icon="x" label={t.close} onPress={close} />
        </View>
        <Txt v="h1" style={{ marginTop: S.md }} accessibilityRole="header">
          {t.trialOfferTitle}
        </Txt>
        <Txt v="h2" style={{ marginTop: S.sm }}>
          {t.trialOfferSub}
        </Txt>
        <View style={[styles.card, styles.cardOn, { marginTop: S.xl }]}>
          <Txt v="h2">{t.premium}</Txt>
          <View style={{ gap: 8, marginTop: S.md }}>
            {t.premiumFeatures.map((f) => (
              <View key={f} style={styles.feature}>
                <Feather name="check" size={16} color={C.brandSoft} style={{ marginTop: 3 }} />
                <Txt v="small" style={{ flex: 1 }}>
                  {f}
                </Txt>
              </View>
            ))}
          </View>
        </View>
        <AiNeeded />
        <Button label={t.trialOfferCta} onPress={() => startTrial(trial)} loading={busy === 'trial'} style={{ marginTop: S.xl }} />
        <Txt v="small" color={C.textDim} style={{ marginTop: S.md }}>
          {fmt(t.trialOfferTerms, { price: trial.price })}
        </Txt>
        {images === 'out' && <InviteOffer />}
        <Button label={t.trialOfferAll} kind="ghost" onPress={() => setTrial(null)} style={{ marginTop: S.lg }} />
        <Button label={t.restore} kind="ghost" onPress={doRestore} loading={busy === 'restore'} style={{ marginTop: S.sm }} />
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

  return (
    <Screen edges={['top', 'bottom']}>
      <View style={styles.header}>
        <IconButton icon="x" label={t.close} onPress={close} />
      </View>
      <Txt v="h1" style={{ marginTop: S.md }} accessibilityRole="header">
        {t.paywallTitle}
      </Txt>
      <Txt v="body" color={C.textDim} style={{ marginTop: 6 }}>
        {t.paywallSub}
      </Txt>

      <AiNeeded />
      {images === 'out' && <InviteOffer />}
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
