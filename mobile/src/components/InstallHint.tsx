import Feather from '@expo/vector-icons/Feather';
import { useEffect, useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { useT } from '@/lib/i18n';
import { R, S, useColors } from '@/lib/theme';
import {
  canPromptInstall,
  dismissInstallHint,
  installHintDismissed,
  isIosBrowser,
  isStandalone,
  isWeb,
  onInstallAvailable,
  promptInstall,
} from '@/lib/web';
import { Txt } from './ui';

/** Website only: invite people to add Sensea to their home screen so it opens like an app. */
export function InstallHint() {
  const C = useColors();
  const t = useT();
  const [, force] = useState(0);
  const [hidden, setHidden] = useState(() => !isWeb || isStandalone() || installHintDismissed());

  useEffect(() => onInstallAvailable(() => force((n) => n + 1)), []);

  const ios = isIosBrowser();
  if (hidden || (!ios && !canPromptInstall())) return null;

  const close = () => {
    dismissInstallHint();
    setHidden(true);
  };

  return (
    <View style={[styles.wrap, { backgroundColor: C.surface, borderColor: C.line }]} accessibilityRole="summary">
      <Feather name="plus-square" size={20} color={C.brandSoft} />
      <View style={{ flex: 1 }}>
        <Txt v="smallSemi">{t.installTitle}</Txt>
        {ios ? (
          <Txt v="tiny" color={C.textDim}>
            {t.installIos}
          </Txt>
        ) : (
          <Pressable accessibilityRole="button" onPress={() => promptInstall().then((ok) => ok && close())}>
            <Txt v="tiny" color={C.brandSoft} style={{ textDecorationLine: 'underline' }}>
              {t.installButton}
            </Txt>
          </Pressable>
        )}
      </View>
      <Pressable accessibilityRole="button" accessibilityLabel={t.cancel} onPress={close} hitSlop={10}>
        <Feather name="x" size={18} color={C.textDim} />
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: S.md,
    marginTop: S.md,
    padding: S.md,
    borderRadius: R.card,
    borderWidth: 1,
  },
});
