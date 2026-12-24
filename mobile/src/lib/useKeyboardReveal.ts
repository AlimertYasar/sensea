import { useEffect, useMemo, useRef, type RefObject } from 'react';
import { Keyboard, Platform, TextInput, type LayoutChangeEvent, type NativeScrollEvent, type NativeSyntheticEvent, type ScrollViewInstance } from 'react-native';

import { revealOffset } from './keyboard';

/**
 * Keeps the focused text field of a ScrollView in view while the keyboard is open. KeyboardAvoidingView only makes the
 * scroll area shorter; the field would stay where it was, behind the keyboard or a pinned button.
 * Spread the result on the ScrollView. (Browsers scroll to the field by themselves.)
 */
export function useKeyboardReveal(scroller: RefObject<ScrollViewInstance | null>, below = 24) {
  const offset = useRef(0);
  const viewport = useRef(0);
  const last = useRef({ field: null as unknown, height: 0 });

  const handlers = useMemo(() => {
    /** `grown`: only when the field itself got taller (a new line), so other changes on the page never pull it back */
    const reveal = (grown = false) => {
      const field = TextInput.State.currentlyFocusedInput();
      const content = scroller.current?.getInnerViewRef();
      if (!field || !content || !Keyboard.isVisible()) return;
      field.measureLayout(
        content,
        (_x: number, top: number, _w: number, height: number) => {
          const taller = last.current.field === field && height > last.current.height;
          last.current = { field, height };
          if (grown && !taller) return;
          const y = revealOffset({ top, height, below, offset: offset.current, viewport: viewport.current });
          if (Math.abs(y - offset.current) > 1) scroller.current?.scrollTo({ y, animated: true });
        },
        () => {}, // the field is not in this ScrollView
      );
    };
    return {
      reveal,
      onLayout: (e: LayoutChangeEvent) => {
        const { height } = e.nativeEvent.layout;
        const shorter = height < viewport.current;
        viewport.current = height;
        if (shorter) reveal();
      },
      onScroll: (e: NativeSyntheticEvent<NativeScrollEvent>) => {
        offset.current = e.nativeEvent.contentOffset.y;
      },
      onContentSizeChange: () => reveal(true),
    };
  }, [scroller, below]);

  const { reveal, ...props } = handlers;
  useEffect(() => {
    if (Platform.OS === 'web') return;
    // also sent when another field is chosen while the keyboard is already open
    const sub = Keyboard.addListener('keyboardDidShow', () => reveal());
    return () => sub.remove();
  }, [reveal]);

  return Platform.OS === 'web' ? null : { ...props, scrollEventThrottle: 16 };
}
