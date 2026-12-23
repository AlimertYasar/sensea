import { test } from 'node:test';
import assert from 'node:assert/strict';
import { FITS, GARMENT_SLOTS, STYLES, STYLE_PREVIEW } from '../src/lib/catalog.ts';
import {
  CARDS, OPENING, QUIZ_LENGTH, SHOWS, WOMENSWEAR_ONLY,
  cardsFor, nextCard, percentages, ranking, separation, toWeights, topStyles, withStyles,
} from '../src/lib/styleQuiz.ts';

/** Plays the whole quiz; `answer(card)` decides. */
function play(fit, answer, styles = STYLES) {
  const cards = cardsFor(fit, styles, STYLE_PREVIEW);
  const answers = [];
  for (let c = nextCard(answers, cards, styles); c; c = nextCard(answers, cards, styles)) answers.push({ card: c, answer: answer(c) });
  return answers;
}
const likes = (...styles) => (c) => (styles.some((s) => (c.weights[s] ?? 0) >= SHOWS) ? 'yes' : 'no');
const sum = (list) => list.reduce((a, x) => a + x.percent, 0);

test('every section has at least two cards for every style, with three or four known pieces', () => {
  for (const fit of FITS)
    for (const s of STYLES) assert.ok(CARDS.filter((c) => c.fits.includes(fit) && c.weights[s] === 1).length >= 2, `${s} / ${fit}`);
  for (const c of CARDS) {
    assert.ok(c.pieces.length >= 3 && c.pieces.length <= 4, c.id);
    for (const [type] of c.pieces) assert.ok(GARMENT_SLOTS[type], `${c.id}: ${type}`);
    for (const s of Object.keys(c.weights)) assert.ok(STYLES.includes(s), `${c.id}: ${s}`);
    const slots = c.pieces.map(([type]) => GARMENT_SLOTS[type]);
    assert.equal(new Set(slots).size, slots.length, `${c.id}: one piece per place`);
  }
  assert.equal(new Set(CARDS.map((c) => c.id)).size, CARDS.length);
});

test('a section only shows its own cards', () => {
  for (const fit of FITS) {
    const cards = cardsFor(fit, STYLES, STYLE_PREVIEW);
    assert.ok(cards.every((c) => c.fits.includes(fit)));
    if (fit !== 'womenswear') assert.ok(cards.every((c) => c.pieces.every(([g]) => !WOMENSWEAR_ONLY.includes(g))), fit);
  }
  assert.ok(cardsFor('womenswear', STYLES).some((c) => c.pieces.some(([g]) => g === 'skirt')));
});

test('twelve different cards; the first eight show every style, whatever is answered', () => {
  for (const fit of FITS)
    for (const answer of [() => 'yes', () => 'no', () => 'maybe', likes('minimal')]) {
      const all = play(fit, answer);
      assert.equal(all.length, QUIZ_LENGTH);
      assert.equal(new Set(all.map((a) => a.card.id)).size, QUIZ_LENGTH);
      const opening = all.slice(0, OPENING);
      for (const s of STYLES) assert.ok(opening.some((a) => (a.card.weights[s] ?? 0) >= SHOWS), `${s} / ${fit}`);
    }
});

test('the last four cards tell the leading styles apart', () => {
  for (const fit of FITS)
    for (const liked of [['classic', 'old_money', 'minimal'], ['sporty', 'streetwear', 'casual']]) {
      const all = play(fit, likes(...liked));
      for (let i = OPENING; i < all.length; i++) {
        const top = ranking(all.slice(0, i), STYLES).slice(0, 3);
        assert.deepEqual([...top].sort(), [...liked].sort());
        assert.ok(separation(all[i].card, top) >= 1, `${all[i].card.id} says something about ${top}`);
      }
      assert.ok(new Set(all.slice(OPENING).map((a) => topStyles(a.card.weights, STYLES)[0])).size > 1, 'not four cards of one style');
    }
});

test('undo: the same answers lead to the same card', () => {
  const cards = cardsFor('unisex', STYLES);
  const all = play('unisex', likes('casual'));
  for (let i = 0; i < all.length; i++) assert.equal(nextCard(all.slice(0, i), cards, STYLES).id, all[i].card.id);
});

test('someone who wears one style gets that style, in every section', () => {
  for (const fit of FITS) for (const s of STYLES) assert.equal(topStyles(toWeights(play(fit, likes(s)), STYLES), STYLES)[0], s, `${s} / ${fit}`);
});

test('percentages always add up to 100', () => {
  for (const fit of FITS)
    for (const answer of [() => 'yes', () => 'no', () => 'maybe', likes('minimal', 'casual'), likes('classic', 'old_money', 'sporty')]) {
      const w = toWeights(play(fit, answer), STYLES);
      const top = topStyles(w, STYLES);
      assert.ok(top.length >= 1 && top.length <= 3);
      assert.equal(sum(percentages(w, top)), 100);
      assert.ok(Object.values(w).every((v) => v >= 0 && v <= 1));
      assert.deepEqual(Object.keys(w).sort(), [...STYLES].sort());
    }
  assert.equal(sum(percentages({ casual: 1, minimal: 1, sporty: 1 }, ['casual', 'minimal', 'sporty'])), 100);
});

test('nothing they would wear, or never sure: casual', () => {
  for (const a of ['no', 'maybe']) {
    const w = toWeights(play('menswear', () => a), STYLES);
    assert.deepEqual(topStyles(w, STYLES), ['casual']);
    assert.deepEqual(percentages(w, ['casual']), [{ style: 'casual', percent: 100 }]);
  }
});

test('styles changed by hand lead in the chosen order', () => {
  const w = withStyles({ minimal: 1, classic: 0.8, casual: 0.5, sporty: 0 }, ['sporty', 'minimal'], STYLES);
  assert.deepEqual(topStyles(w, STYLES).slice(0, 2), ['sporty', 'minimal']);
  assert.ok(w.classic < w.minimal && w.casual < w.minimal);
  assert.equal(sum(percentages(w, ['sporty', 'minimal'])), 100);
  const one = withStyles({ minimal: 1 }, ['casual'], STYLES);
  assert.equal(topStyles(one, STYLES)[0], 'casual');
});

test('a style without cards yet joins with its preview picture', () => {
  const styles = [...STYLES, 'preppy'];
  const cards = cardsFor('menswear', styles, { preppy: { garments: ['polo', 'skirt', 'loafers'], colors: ['#fff', '#000', '#222'] } });
  const extra = cards.find((c) => c.weights.preppy === 1);
  assert.deepEqual(extra.pieces.map(([g]) => g), ['polo', 'loafers']);
  const answers = [];
  for (let i = 0; i < OPENING; i++) answers.push({ card: nextCard(answers, cards, styles), answer: 'yes' });
  assert.ok(answers.some((a) => a.card === extra));
});
