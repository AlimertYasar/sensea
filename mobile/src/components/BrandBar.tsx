import type { ReactNode } from 'react';
import { router, usePathname } from 'expo-router';
import { StyleSheet, View } from 'react-native';

import { useT } from '@/lib/i18n';
import { useDiscoverOpen } from '@/lib/serviceWatch';
import { S, T, useColors } from '@/lib/theme';
import { IconButton, Txt } from './ui';

/** Top of the main tabs: Discover on the left, the SENSEA wordmark in the middle, an optional action on the right. */
export function BrandBar({ right, tint }: { right?: ReactNode; /** nightInk on the night */ tint?: string }) {
  const C = useColors();
  const t = useT();
  const open = useDiscoverOpen();
  const here = usePathname() === '/discover';
  return (
    <View style={styles.bar}>
      {open && !here && (
        <View style={styles.left}>
          <IconButton icon="compass" label={t.discoverOpen} color={tint} onPress={() => router.navigate('/discover')} />
        </View>
      )}
      <Txt v="brand" color={tint ?? C.ink} accessibilityLabel="Sensea" style={styles.mark}>
        SENSEA
      </Txt>
      {right ? <View style={styles.right}>{right}</View> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  bar: { minHeight: 56, marginTop: S.xs, alignItems: 'center', justifyContent: 'center' },
  // tracking is added after every letter, the last one too: pad the left so the word sits in the middle
  mark: { paddingLeft: T.brand.letterSpacing },
  left: { position: 'absolute', left: -10, top: 0, bottom: 0, justifyContent: 'center' },
  right: { position: 'absolute', right: 0, top: 0, bottom: 0, flexDirection: 'row', alignItems: 'center' },
});
