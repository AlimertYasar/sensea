import { test } from 'node:test';
import assert from 'node:assert/strict';
import { revealOffset } from '../src/lib/keyboard.ts';

test('a field behind the keyboard is scrolled up with the room under it', () => {
  // Bugün on an iPhone 15 Pro: the text starts at 415, 447 is left above the button and the keyboard
  assert.equal(revealOffset({ top: 415, height: 120, below: 84, offset: 0, viewport: 447 }), 172);
});

test('a field in view stays where it is', () => {
  assert.equal(revealOffset({ top: 200, height: 50, below: 24, offset: 0, viewport: 447 }), 0);
  assert.equal(revealOffset({ top: 415, height: 120, below: 84, offset: 250, viewport: 447 }), 250);
});

test('a field scrolled off the top comes back with a little air', () => {
  assert.equal(revealOffset({ top: 100, height: 50, below: 24, offset: 400, viewport: 300 }), 84);
});

test('little room: the field first; a text taller than the view shows its end', () => {
  assert.equal(revealOffset({ top: 300, height: 150, below: 84, offset: 0, viewport: 160 }), 300);
  assert.equal(revealOffset({ top: 300, height: 400, below: 84, offset: 0, viewport: 200 }), 500);
});
