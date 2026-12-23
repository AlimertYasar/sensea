import Feather from '@expo/vector-icons/Feather';
import { useEffect, useMemo, useState, type ReactNode } from 'react';
import { Animated, PanResponder, Platform, StyleSheet, useWindowDimensions, View } from 'react-native';
import { useReducedMotion } from 'react-native-reanimated';

import { R, S, makeStyles, useColors, withAlpha } from '@/lib/theme';
import { Txt } from './ui';

export type Way = 'left' | 'right' | 'up';

/**
 * A card that can be thrown left or right. `leaving` makes it go by itself (a button was pressed); `onGone` is called
 * when it has left the screen. Give every new card its own `key`.
 */
export function SwipeCard({
  leaving,
  onSwipe,
  onGone,
  leftLabel,
  rightLabel,
  children,
}: {
  leaving: Way | null;
  onSwipe: (way: 'left' | 'right') => void;
  onGone: (way: Way) => void;
  leftLabel: string;
  rightLabel: string;
  children: ReactNode;
}) {
  const C = useColors();
  const styles = useStyles();
  const { width } = useWindowDimensions();
  const still = useReducedMotion();
  const native = Platform.OS !== 'web';
  const [x] = useState(() => new Animated.Value(0));
  const [show] = useState(() => new Animated.Value(still ? 1 : 0));

  useEffect(() => {
    Animated.timing(show, { toValue: 1, duration: still ? 0 : 200, useNativeDriver: native }).start();
  }, [show, still, native]);

  useEffect(() => {
    if (!leaving) return;
    const anim =
      leaving === 'up' || still
        ? Animated.timing(show, { toValue: 0, duration: still ? 0 : 160, useNativeDriver: native })
        : Animated.timing(x, { toValue: (leaving === 'left' ? -1 : 1) * Math.min(width, 640) * 1.2, duration: 200, useNativeDriver: native });
    anim.start(({ finished }) => finished && onGone(leaving));
    // once per card; onGone only moves on to the next one
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [leaving]);

  const pan = useMemo(
    () =>
      PanResponder.create({
        onMoveShouldSetPanResponder: (_, g) => !leaving && Math.abs(g.dx) > 10 && Math.abs(g.dx) > Math.abs(g.dy) * 1.5,
        onPanResponderMove: (_, g) => x.setValue(g.dx),
        onPanResponderTerminationRequest: () => false,
        onPanResponderRelease: (_, g) => {
          const far = Math.abs(g.dx) > Math.min(width, 640) * 0.3 || (Math.abs(g.dx) > 40 && Math.abs(g.vx) > 0.6);
          if (far) onSwipe(g.dx < 0 ? 'left' : 'right');
          else Animated.spring(x, { toValue: 0, bounciness: 4, useNativeDriver: native }).start();
        },
        onPanResponderTerminate: () => Animated.spring(x, { toValue: 0, useNativeDriver: native }).start(),
      }),
    [leaving, onSwipe, width, x, native],
  );

  const badge = (side: 'left' | 'right') => {
    const d = side === 'left' ? -1 : 1;
    return (
      <Animated.View
        pointerEvents="none"
        aria-hidden
        style={[
          styles.badge,
          side === 'left' ? { right: S.lg } : { left: S.lg },
          { opacity: x.interpolate({ inputRange: d < 0 ? [-110, -20, 0] : [0, 20, 110], outputRange: d < 0 ? [1, 0, 0] : [0, 0, 1], extrapolate: 'clamp' }) },
        ]}>
        <Feather name={side === 'left' ? 'x' : 'check'} size={16} color={C.nightInk} />
        <Txt v="smallSemi" color={C.nightInk}>
          {side === 'left' ? leftLabel : rightLabel}
        </Txt>
      </Animated.View>
    );
  };

  return (
    <Animated.View
      {...pan.panHandlers}
      testID="swipe-card"
      style={[
        styles.card,
        {
          opacity: show,
          transform: [
            { translateX: x },
            { rotate: x.interpolate({ inputRange: [-width, 0, width], outputRange: ['-10deg', '0deg', '10deg'] }) },
            { scale: show.interpolate({ inputRange: [0, 1], outputRange: [0.96, 1] }) },
          ],
        },
      ]}>
      {children}
      <View pointerEvents="none" style={StyleSheet.absoluteFill}>
        {badge('left')}
        {badge('right')}
      </View>
    </Animated.View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    // web: sideways moves belong to the card, vertical ones scroll the page
    card: Platform.OS === 'web' ? ({ touchAction: 'pan-y', userSelect: 'none', cursor: 'grab' } as object) : {},
    badge: {
      position: 'absolute',
      top: S.lg,
      flexDirection: 'row',
      alignItems: 'center',
      gap: 6,
      paddingHorizontal: 14,
      minHeight: 36,
      borderRadius: R.pill,
      backgroundColor: withAlpha(C.nightTop, 0.9),
    },
  }),
);
