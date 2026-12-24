import Feather from '@expo/vector-icons/Feather';
import { useEffect, type ReactNode } from 'react';
import { StyleSheet, useWindowDimensions, View } from 'react-native';
import { GestureDetector, GestureHandlerRootView, usePanGesture } from 'react-native-gesture-handler';
import Animated, {
  Easing,
  interpolate,
  useAnimatedReaction,
  useAnimatedStyle,
  useReducedMotion,
  useSharedValue,
  withSpring,
  withTiming,
  type SharedValue,
} from 'react-native-reanimated';
import { scheduleOnRN } from 'react-native-worklets';

import { R, S, makeStyles, useColors, withAlpha } from '@/lib/theme';
import { Txt } from './ui';

export type Way = 'left' | 'right' | 'up';

export interface DeckItem {
  /** stays the same when a waiting card comes to the front, so its photo is already there */
  key: string;
  /** null = the card in front; otherwise the ways out of the front card that bring this one up */
  after: Way[] | null;
  node: ReactNode;
}

/**
 * Cards that are thrown left or right, with the one that comes next already waiting underneath. The finger, the throw
 * and the card below all move on the UI thread, so nothing the app is doing can make them stutter.
 * `leaving` makes the front card go by itself (a button was pressed); `onGone` is called when it is out of sight.
 */
export function SwipeDeck({
  items,
  height,
  leaving,
  locked,
  onSwipe,
  onGone,
  leftLabel,
  rightLabel,
}: {
  items: DeckItem[];
  height: number;
  leaving: Way | null;
  /** the front card is on its way out */
  locked: boolean;
  /** a throw has begun */
  onSwipe: (way: Way) => void;
  onGone: (way: Way) => void;
  leftLabel: string;
  rightLabel: string;
}) {
  // where the front card is; the waiting ones follow it
  const leadX = useSharedValue(0);
  const leadUp = useSharedValue(0);
  return (
    <GestureHandlerRootView style={{ height }}>
      {items.map((it) => (
        <DeckCard
          key={it.key}
          after={it.after}
          leadX={leadX}
          leadUp={leadUp}
          leaving={it.after ? null : leaving}
          locked={locked}
          onSwipe={onSwipe}
          onGone={onGone}
          leftLabel={leftLabel}
          rightLabel={rightLabel}>
          {it.node}
        </DeckCard>
      ))}
    </GestureHandlerRootView>
  );
}

function DeckCard({
  after,
  leadX,
  leadUp,
  leaving,
  locked,
  onSwipe,
  onGone,
  leftLabel,
  rightLabel,
  children,
}: {
  after: Way[] | null;
  leadX: SharedValue<number>;
  leadUp: SharedValue<number>;
  leaving: Way | null;
  locked: boolean;
  onSwipe: (way: Way) => void;
  onGone: (way: Way) => void;
  leftLabel: string;
  rightLabel: string;
  children: ReactNode;
}) {
  const styles = useStyles();
  const { width } = useWindowDimensions();
  const still = useReducedMotion();
  const front = !after;
  const w = Math.min(width, 640);
  const out = w * 1.2;
  const x = useSharedValue(0);
  const up = useSharedValue(0);
  const from = useSharedValue(0);
  // a card that was waiting is already in full view when its turn comes; others (the first, one taken back) fade in
  const show = useSharedValue(front && !still ? 0 : 1);

  useEffect(() => {
    show.set(withTiming(1, { duration: 180 }));
  }, [show]);

  useAnimatedReaction(
    () => [x.get(), up.get()],
    ([dx, dy]) => {
      if (!front) return;
      leadX.set(dx);
      leadUp.set(dy);
    },
    [front],
  );

  useEffect(() => {
    if (!leaving) return;
    const done = (finished?: boolean) => {
      'worklet';
      if (finished) scheduleOnRN(onGone, leaving);
    };
    if (leaving === 'up' || still) up.set(withTiming(1, { duration: still ? 0 : 200 }, done));
    else x.set(withTiming(leaving === 'left' ? -out : out, { duration: 280, easing: Easing.inOut(Easing.quad) }, done));
    // once per card; onGone only moves on to the next one
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [leaving]);

  const pan = usePanGesture({
    enabled: front && !locked,
    activeOffsetX: [-8, 8],
    failOffsetY: [-14, 14],
    onActivate: (e) => {
      'worklet';
      from.set(e.translationX - x.get()); // no jump by the distance it took to recognise the swipe
    },
    onUpdate: (e) => {
      'worklet';
      x.set(e.translationX - from.get());
    },
    onDeactivate: (e) => {
      'worklet';
      const dx = x.get();
      const v = e.velocityX;
      const thrown = !e.canceled && (Math.abs(dx) > w * 0.28 || (Math.abs(dx) > 24 && Math.abs(v) > 500 && v * dx > 0));
      if (!thrown) {
        x.set(withSpring(0, { mass: 1, damping: 24, stiffness: 260, velocity: v }));
        return;
      }
      const way: Way = dx < 0 ? 'left' : 'right';
      // goes on at the speed of the finger
      const duration = Math.max(120, Math.min(260, ((out - Math.abs(dx)) / Math.max(Math.abs(v), 1)) * 1000));
      scheduleOnRN(onSwipe, way);
      x.set(
        withTiming(way === 'left' ? -out : out, { duration, easing: Easing.out(Easing.quad) }, (finished) => {
          if (finished) scheduleOnRN(onGone, way);
        }),
      );
    },
  });

  const card = useAnimatedStyle(() => {
    if (!after) {
      return {
        opacity: show.get() * (1 - up.get()),
        transform: [{ translateX: x.get() }, { translateY: -32 * up.get() }, { rotate: `${interpolate(x.get(), [-width, 0, width], [-10, 0, 10])}deg` }, { scale: 1 }],
      };
    }
    const dx = leadX.get();
    const lift = leadUp.get();
    const next = (dx < 0 && after.includes('left')) || (dx > 0 && after.includes('right')) || (lift > 0 && after.includes('up'));
    const near = Math.min(1, Math.max(Math.abs(dx) / (w * 0.5), lift));
    return {
      opacity: next ? 1 : 0,
      transform: [{ translateX: 0 }, { translateY: 0 }, { rotate: '0deg' }, { scale: 0.94 + 0.06 * near }],
    };
  }, [after, w, width]);

  return (
    <GestureDetector gesture={pan} touchAction="pan-y" userSelect="none">
      <Animated.View
        testID={front ? 'swipe-card' : undefined}
        aria-hidden={!front}
        accessibilityElementsHidden={!front}
        importantForAccessibility={front ? 'auto' : 'no-hide-descendants'}
        style={[styles.card, { zIndex: front ? 1 : 0, pointerEvents: front ? 'auto' : 'none' }, card]}>
        {children}
        <View style={[StyleSheet.absoluteFill, { pointerEvents: 'none' }]}>
          <Badge side="left" label={leftLabel} x={x} />
          <Badge side="right" label={rightLabel} x={x} />
        </View>
      </Animated.View>
    </GestureDetector>
  );
}

/** The answer the card is being thrown to. */
function Badge({ side, label, x }: { side: 'left' | 'right'; label: string; x: SharedValue<number> }) {
  const C = useColors();
  const styles = useStyles();
  const seen = useAnimatedStyle(() => ({ opacity: interpolate(side === 'left' ? -x.get() : x.get(), [20, 110], [0, 1], 'clamp') }), [side]);
  return (
    <Animated.View aria-hidden style={[styles.badge, side === 'left' ? { right: S.lg } : { left: S.lg }, seen]}>
      <Feather name={side === 'left' ? 'x' : 'check'} size={16} color={C.nightInk} />
      <Txt v="smallSemi" color={C.nightInk}>
        {label}
      </Txt>
    </Animated.View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    card: { position: 'absolute', left: 0, right: 0, top: 0 },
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
