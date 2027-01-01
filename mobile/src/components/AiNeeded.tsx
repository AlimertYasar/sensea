import { openPermission, useAi } from '@/lib/askAi';
import { useT } from '@/lib/i18n';
import { useStore } from '@/lib/store';
import { S } from '@/lib/theme';
import { Button, Panel, Txt } from './ui';

/** Before paying: what of the plans stays closed while AI isn't allowed. Nothing to say once it is. */
export function AiNeeded() {
  const t = useT();
  const pointsOn = useStore((s) => s.pointsOn);
  if (useAi() === 'on') return null;
  return (
    <Panel style={{ marginTop: S.xl, gap: S.sm }}>
      <Txt v="title">{t.paywallAiTitle}</Txt>
      <Txt v="small">{pointsOn ? t.paywallAiBodyPoints : t.paywallAiBody}</Txt>
      <Button small kind="ghost" label={t.aiOpen} onPress={() => void openPermission()} style={{ alignSelf: 'flex-start', marginTop: S.xs }} />
    </Panel>
  );
}
