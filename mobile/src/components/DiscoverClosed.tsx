import { useT } from '@/lib/i18n';
import { goBack } from '@/lib/openTab';
import { S, useColors } from '@/lib/theme';
import { Screen, TopBar, Txt } from './ui';

/** Discover was closed from the admin panel while one of its pages was open, or a link led here. */
export function DiscoverClosed() {
  const C = useColors();
  const t = useT();
  return (
    <Screen>
      <TopBar onBack={() => goBack('/')} />
      <Txt v="body" color={C.muted} style={{ textAlign: 'center', paddingVertical: S.xxxl }}>
        {t.discoverClosed}
      </Txt>
    </Screen>
  );
}
