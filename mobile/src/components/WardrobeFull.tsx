import { router } from 'expo-router';
import { View } from 'react-native';

import { Button, Txt } from '@/components/ui';
import { fmt, useT } from '@/lib/i18n';
import { S, useColors } from '@/lib/theme';

/** The plan holds no more pieces: what is there stays and is used as before. */
export function WardrobeFull({ limit }: { limit: number }) {
  const C = useColors();
  const t = useT();
  return (
    <View testID="wardrobe-full" style={{ gap: S.sm }}>
      <Txt v="h3">{t.wardrobeFull}</Txt>
      <Txt v="body" color={C.muted}>
        {fmt(t.wardrobeFullBody, { n: limit })}
      </Txt>
      <Button label={t.plansSee} onPress={() => router.push('/paywall')} style={{ marginTop: S.md }} />
    </View>
  );
}
