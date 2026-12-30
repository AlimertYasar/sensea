import { useEffect } from 'react';
import { Linking, View } from 'react-native';

import { CodeCard } from './CodeCard';
import { useCodeAnswer } from './InviteCode';
import { Button, Screen, Txt } from './ui';
import { useT } from '@/lib/i18n';
import { plain } from '@/lib/invite';
import { track } from '@/lib/monitoring';
import { useSession } from '@/lib/session';
import { S, useColors } from '@/lib/theme';

// Set in the website's build once the app is in the stores; until then their buttons stay hidden
const STORES = [
  { name: 'App Store', url: process.env.EXPO_PUBLIC_APP_STORE_URL },
  { name: 'Google Play', url: process.env.EXPO_PUBLIC_PLAY_STORE_URL },
].filter((s) => s.url?.startsWith('https://'));

/** Website: what an invite link (sensea.style/?ref=CODE) opens first. */
export function InviteLink() {
  const C = useColors();
  const t = useT();
  const code = useSession((s) => s.invite) ?? '';
  const answer = useCodeAnswer(code);
  const gone = answer?.valid === false;
  useEffect(() => {
    track('invite_link');
  }, []);
  return (
    <Screen edges={['top', 'bottom']}>
      <Txt v="brand" color={C.ink} accessibilityLabel="Sensea" style={{ textAlign: 'center', marginTop: S.lg }}>
        SENSEA
      </Txt>
      <Txt v="h1" accessibilityRole="header" style={{ marginTop: S.xl }}>
        {t.inviteLinkTitle}
      </Txt>
      {gone ? (
        <Txt v="body" color={C.textDim} style={{ marginTop: S.md }}>
          {t.inviteGone}
        </Txt>
      ) : (
        <>
          {!!answer?.images && (
            <Txt v="body" color={C.textDim} style={{ marginTop: S.md }}>
              {plain(t.invitePromise, { n: answer.images, m: answer.invites })}
            </Txt>
          )}
          <CodeCard label={t.inviteLinkCode} code={code} />
          {STORES.length > 0 && (
            <Txt v="body" color={C.textDim} style={{ marginTop: S.lg }}>
              {t.inviteLinkApp}
            </Txt>
          )}
        </>
      )}
      <View style={{ gap: S.sm, marginTop: S.xl }}>
        {STORES.map((s) => (
          <Button key={s.name} label={s.name} onPress={() => Linking.openURL(s.url!)} />
        ))}
        <Button label={t.inviteLinkWeb} kind={STORES.length ? 'ghost' : 'primary'} onPress={() => useSession.setState({ invited: false })} />
      </View>
    </Screen>
  );
}
