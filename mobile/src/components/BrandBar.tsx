import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';

import { S, T, useColors } from '@/lib/theme';
import { Txt } from './ui';

/** Top of the main tabs: the SENSEA wordmark in the middle, an optional action on the right. */
export function BrandBar({ right, tint }: { right?: ReactNode; /** nightInk on the night */ tint?: string }) {
  const C = useColors();
  return (
    <View style={styles.bar}>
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
  right: { position: 'absolute', right: 0, top: 0, bottom: 0, flexDirection: 'row', alignItems: 'center' },
});
