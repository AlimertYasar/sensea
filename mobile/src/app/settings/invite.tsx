import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Platform, Share, StyleSheet, View } from 'react-native';

import { CodeCard } from '@/components/CodeCard';
import { DeviceNote } from '@/components/DeviceNote';
import { InviteCode } from '@/components/InviteCode';
import { Button, Screen, TopBar, Txt, useLargeText } from '@/components/ui';
import { refreshAccount } from '@/lib/account';
import { addInvite, ApiError, getInvite, type InvitedFriend, type InviteInfo } from '@/lib/api';
import { copyText } from '@/lib/clipboard';
import { useLocale, useT } from '@/lib/i18n';
import { friendText, howText, plain, rewardText } from '@/lib/invite';
import { track } from '@/lib/monitoring';
import { forgetInvite, updateAccount, useSession } from '@/lib/session';
import { S, makeStyles, useColors } from '@/lib/theme';

export default function Invite() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const large = useLargeText();
  const [info, setInfo] = useState<InviteInfo | null>(null);
  const [failed, setFailed] = useState(false);
  const [sent, setSent] = useState(false);
  const [added, setAdded] = useState(false);

  const load = useCallback(
    () =>
      getInvite(true).then(
        (i) => {
          setInfo(i);
          setFailed(false);
        },
        () => setFailed(true),
      ),
    [],
  );
  useEffect(() => {
    void load();
    void refreshAccount(); // a reward may have arrived
  }, [load]);

  const share = async () => {
    if (!info) return;
    const message = plain(t.inviteMessage, { code: info.code, link: info.link.replace(/^https?:\/\//, '') });
    track('invite_share');
    try {
      if (Platform.OS !== 'web') await Share.share({ message });
      else {
        const nav = globalThis.navigator as Navigator | undefined;
        if (nav?.share) await nav.share({ text: message });
        else setSent(await copyText(message));
      }
    } catch {} // closed without sharing
  };

  return (
    <Screen>
      <TopBar />
      <Txt v="h1" accessibilityRole="header">
        {t.inviteTitle}
      </Txt>
      {!info ? (
        <View style={styles.loading}>
          {failed ? (
            <>
              <Txt v="small" color={C.textDim}>
                {t.errNetwork}
              </Txt>
              <Button label={t.discoverRetry} kind="ghost" onPress={load} style={{ marginTop: S.lg }} />
            </>
          ) : (
            <ActivityIndicator color={C.textDim} />
          )}
        </View>
      ) : (
        <>
          <Txt v="body" color={C.textDim} style={{ marginTop: S.sm }}>
            {howText(t, info)}
          </Txt>
          <CodeCard label={t.inviteCode} code={info.code}>
            <Button label={sent ? t.copied : t.inviteShare} icon={sent ? 'check' : 'share'} onPress={share} style={!large && { flex: 1 }} />
          </CodeCard>

          <Progress info={info} />
          <Notes info={info} />
          {added ? (
            <Txt v="body" color={C.textDim} style={{ marginTop: S.xl }} accessibilityLiveRegion="polite">
              {t.inviteAdded}
            </Txt>
          ) : (
            info.code_days > 0 && (
              <AddCode
                days={info.code_days}
                onAdded={() => {
                  setAdded(true);
                  void load();
                }}
              />
            )
          )}
          {info.friends.length > 0 && (
            <View style={{ marginTop: S.xl }}>
              <Txt v="h3" accessibilityRole="header" style={{ marginBottom: S.xs }}>
                {t.inviteList}
              </Txt>
              {info.friends.map((f) => (
                <Friend key={f.n} f={f} />
              ))}
            </View>
          )}
          <DeviceNote />
        </>
      )}
    </Screen>
  );
}

function Progress({ info }: { info: InviteInfo }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  if (info.paused) {
    return (
      <Txt v="body" color={C.textDim} style={{ marginTop: S.xl }}>
        {t.invitePaused}
      </Txt>
    );
  }
  if (!info.next) {
    return (
      <Txt v="body" color={C.textDim} style={{ marginTop: S.xl }}>
        {t.inviteAll}
      </Txt>
    );
  }
  const { need, tier } = info.next;
  const n = Math.min(info.qualified, need);
  return (
    <View style={{ marginTop: S.xl, gap: S.sm }}>
      <View style={styles.head}>
        <Txt v="body" style={{ flex: 1 }}>
          {plain(t.inviteNext, { reward: rewardText(t, tier, info) })}
        </Txt>
        <Txt v="body" color={C.textDim}>
          {n} / {need}
        </Txt>
      </View>
      <View style={styles.track} accessible accessibilityRole="progressbar" accessibilityLabel={plain(t.inviteNext, { reward: rewardText(t, tier, info) })} accessibilityValue={{ min: 0, max: need, now: n }}>
        {n > 0 && <View style={[styles.fill, { width: `${(n / need) * 100}%` }]} />}
      </View>
    </View>
  );
}

/** Images that are left, and months that wait for a plan to end. */
function Notes({ info }: { info: InviteInfo }) {
  const C = useColors();
  const t = useT();
  const lines = [
    info.extra === 1 ? t.inviteExtraOne : info.extra > 1 ? plain(t.inviteExtra, { n: info.extra }) : null,
    ...info.waiting.map((w) => plain(t.inviteWaiting, { reward: rewardText(t, w.tier, info), when: t.inviteWhen[w.for] })),
  ].filter((x): x is string => !!x);
  return lines.map((x) => (
    <Txt key={x} v="small" color={C.textDim} style={{ marginTop: S.md }}>
      {x}
    </Txt>
  ));
}

function Friend({ f }: { f: InvitedFriend }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const day = f.at ? new Date(f.at * 1000).toLocaleDateString(locale === 'tr' ? 'tr-TR' : 'en-US', { day: 'numeric', month: 'long' }) : null;
  return (
    <View style={styles.friend}>
      <View style={styles.head}>
        <Txt v="body" style={{ flex: 1 }}>
          {[plain(t.inviteNth, { n: f.n }), day].filter(Boolean).join(' · ')}
        </Txt>
        <Txt v="small" color={f.counted ? C.text : C.textDim}>
          {f.counted ? t.inviteCounted : t.inviteJoined}
        </Txt>
      </View>
      <Txt v="small" color={C.textDim}>
        {friendText(t, f)}
      </Txt>
    </View>
  );
}

/** A code forgotten at sign-up: once, in the first days. */
function AddCode({ days, onAdded }: { days: number; onAdded: () => void }) {
  const C = useColors();
  const t = useT();
  const [open, setOpen] = useState(false);
  const [code, setCode] = useState(useSession.getState().invite ?? '');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const add = async () => {
    setBusy(true);
    setError(null);
    try {
      const { account } = await addInvite(code);
      void forgetInvite();
      await updateAccount(account);
      onAdded();
    } catch (e) {
      const c = e instanceof ApiError ? e.code : 'server';
      const why: Partial<Record<string, string>> = {
        INVITE_OWN: t.inviteOwn, INVITE_GONE: t.inviteGone, INVITE_LATE: t.inviteLate, INVITE_USED: t.inviteUsed, network: t.errNetwork, rate: t.errRate,
      };
      setError(why[c] ?? t.errOther);
    } finally {
      setBusy(false);
    }
  };

  return (
    <View style={{ marginTop: S.xl, gap: S.md }}>
      <Txt v="small" color={C.textDim}>
        {plain(t.inviteLateAsk, { n: days })}
      </Txt>
      {open && (
        <InviteCode
          value={code}
          onChange={(v) => {
            setCode(v);
            setError(null);
          }}
          gone={t.inviteGone}
          error={error}
        />
      )}
      <Button label={t.inviteAdd} kind="ghost" onPress={open ? add : () => setOpen(true)} loading={busy} disabled={open && !code} />
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    loading: { paddingVertical: 60, alignItems: 'center' },
    head: { flexDirection: 'row', alignItems: 'baseline', gap: S.md },
    track: { height: 6, borderRadius: 3, backgroundColor: C.surfaceHigh, overflow: 'hidden' },
    fill: { height: '100%', borderRadius: 3, backgroundColor: C.accent },
    friend: { paddingVertical: S.md, gap: 4, borderBottomWidth: 1, borderBottomColor: C.line },
  }),
);
