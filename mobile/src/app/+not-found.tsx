import { router, Stack } from 'expo-router';
import { View } from 'react-native';

import { Button, Screen, Txt } from '@/components/ui';
import { useT } from '@/lib/i18n';
import { S, useColors } from '@/lib/theme';

export default function NotFound() {
  const C = useColors();
  const t = useT();
  return (
    <Screen edges={['top', 'bottom']} scroll={false}>
      <Stack.Screen options={{ title: t.notFoundTitle }} />
      <View style={{ flex: 1, justifyContent: 'center', gap: S.md }}>
        <Txt v="h1" accessibilityRole="header">
          {t.notFoundTitle}
        </Txt>
        <Txt v="body" color={C.textDim}>
          {t.notFoundBody}
        </Txt>
        <Button label={t.goHome} onPress={() => router.replace('/')} style={{ marginTop: S.lg }} />
      </View>
    </Screen>
  );
}
