import Feather from '@expo/vector-icons/Feather';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Platform, Share, StyleSheet, View } from 'react-native';

import { Button, Screen, TopBar, Txt } from '@/components/ui';
import { refreshAccount } from '@/lib/account';
import { getInvite, type InviteInfo } from '@/lib/api';
import { fmt, useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { F, R, S, makeStyles, useColors } from '@/lib/theme';

export default function Invite() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const [info, setInfo] = useState<InviteInfo | null>(null);
  const [failed, setFailed] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    getInvite()
      .then(setInfo)
      .catch(() => setFailed(true));
    refreshAccount(); // a reward may have arrived
  }, []);

  const share = async () => {
    if (!info) return;
    const message = fmt(t.inviteMessage, { link: info.link });
    track('invite_share');
    try {
      if (Platform.OS === 'web') {
        const nav = globalThis.navigator as Navigator | undefined;
        if (nav?.share) await nav.share({ text: message });
        else {
          await nav?.clipboard?.writeText(info.link);
          setCopied(true);
        }
      } else {
        await Share.share({ message });
      }
    } catch {}
  };

  const goals = [
    { need: 3, label: t.inviteGoal3 },
    { need: 20, label: t.inviteGoal20 },
  ];

  return (
    <Screen>
      <TopBar />
      <Txt v="h1" accessibilityRole="header">
        {t.inviteTitle}
      </Txt>
      <Txt v="body" color={C.textDim} style={{ marginTop: S.sm }}>
        {t.inviteHint}
      </Txt>

      {!info ? (
        <View style={styles.loading}>
          {failed ? (
            <Txt v="small" color={C.textDim}>
              {t.errNetwork}
            </Txt>
          ) : (
            <ActivityIndicator color={C.textDim} />
          )}
        </View>
      ) : (
        <>
          <View style={styles.codeBox}>
            <Txt v="label" color={C.textFaint}>
              {t.inviteCode.toLocaleUpperCase('tr')}
            </Txt>
            <Txt style={styles.code} selectable accessibilityLabel={info.code.split('').join(' ')}>
              {info.code}
            </Txt>
            <Txt v="small" color={C.textDim} selectable numberOfLines={1}>
              {info.link.replace(/^https?:\/\//, '')}
            </Txt>
          </View>
          <Button label={copied ? t.inviteCopied : t.inviteShare} icon={copied ? 'check' : 'share'} onPress={share} style={{ marginTop: S.md }} />

          <Txt v="smallSemi" style={{ marginTop: S.xl }} accessibilityLiveRegion="polite">
            {fmt(t.inviteCount, { q: info.qualified, n: info.invited })}
          </Txt>
          {goals.map((g) => {
            const done = info.qualified >= g.need;
            const p = Math.min(1, info.qualified / g.need);
            return (
              <View key={g.need} style={styles.goal}>
                <View style={styles.goalHead}>
                  <Txt v="body" style={{ flex: 1 }}>
                    {g.label}
                  </Txt>
                  {done ? (
                    <View style={styles.done}>
                      <Feather name="check" size={13} color={C.onBrand} />
                      <Txt v="tiny" color={C.onBrand}>
                        {t.inviteDone}
                      </Txt>
                    </View>
                  ) : (
                    <Txt v="smallSemi" color={C.textDim}>
                      {Math.min(info.qualified, g.need)} / {g.need}
                    </Txt>
                  )}
                </View>
                <View style={styles.track}>
                  <View style={[styles.fill, { width: `${Math.max(p * 100, p > 0 ? 4 : 0)}%` }]} />
                </View>
              </View>
            );
          })}
        </>
      )}
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    loading: { paddingVertical: 60, alignItems: 'center' },
    codeBox: {
      marginTop: S.xl,
      padding: S.xl,
      borderRadius: R.card,
      borderWidth: 1,
      borderColor: C.line,
      backgroundColor: C.surface,
      alignItems: 'center',
      gap: 6,
    },
    code: { fontFamily: F.display, fontSize: 40, lineHeight: 46, letterSpacing: 6, color: C.text },
    goal: { marginTop: S.lg },
    goalHead: { flexDirection: 'row', alignItems: 'center', marginBottom: 8 },
    track: { height: 8, borderRadius: 4, backgroundColor: C.surfaceHigh, overflow: 'hidden' },
    fill: { height: '100%', borderRadius: 4, backgroundColor: C.brand },
    done: { flexDirection: 'row', alignItems: 'center', gap: 4, paddingHorizontal: 8, paddingVertical: 3, borderRadius: 999, backgroundColor: C.brand },
  }),
);
