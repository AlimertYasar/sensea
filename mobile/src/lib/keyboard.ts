// Where a form has to scroll so the field being typed in stays in view above the keyboard. Pure (tests/keyboard.test.mjs).

export interface FieldInView {
  /** the field's place in the scrolled content */
  top: number;
  height: number;
  /** what should also be seen under the field (its counter, the next button) */
  below: number;
  /** current scroll position, and the height left for the scroll area above the keyboard */
  offset: number;
  viewport: number;
}

/** Air kept over a field that had to be scrolled down to. */
const ABOVE = 16;

/** The scroll position that shows the field; the current one when it is already in view. */
export function revealOffset({ top, height, below, offset, viewport }: FieldInView): number {
  // no room for everything: the field itself comes first, and of a long text its end, where one types
  const room = Math.max(0, Math.min(below, viewport - height));
  const bottom = top + height + room;
  if (bottom > offset + viewport) return Math.max(0, bottom - viewport);
  if (top < offset && height + ABOVE <= viewport) return Math.max(0, top - ABOVE);
  return offset;
}
