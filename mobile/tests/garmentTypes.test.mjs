// The detailed garment types and the styles that came with them.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const { MORE_TYPES, WOMENSWEAR_EXTRA, basic } = await import('../src/lib/garmentTypes.ts');
const { BASIC_SLOTS, FITS, GARMENT_SLOTS, STYLES, STYLE_PREVIEW, stylesFor } = await import('../src/lib/catalog.ts');
const quiz = await import('../src/lib/styleQuiz.ts');
const { layerOf } = await import('../src/lib/tryon.ts');
const { CARDS, OPENING, QUIZ_LENGTH, SHOWS, cardsFor, nextCard, photoKey, styleLook, toWeights, topStyles, womensOnly } = quiz;

function play(fit, answer) {
  const styles = stylesFor(fit);
  const cards = cardsFor(fit, styles, STYLE_PREVIEW);
  const answers = [];
  for (let c = nextCard(answers, cards, styles); c; c = nextCard(answers, cards, styles)) answers.push({ card: c, answer: answer(c) });
  return answers;
}

test('every detailed type belongs to a basic type in the same place', () => {
  for (const [t, [base, slot]] of Object.entries(MORE_TYPES)) assert.ok(!BASIC_SLOTS[t] && BASIC_SLOTS[base] === slot && GARMENT_SLOTS[t] === slot, t);
  for (const t of WOMENSWEAR_EXTRA) assert.ok(MORE_TYPES[t], t);
  assert.equal(basic('knee_boots'), 'boots');
  assert.equal(basic('boots'), 'boots');
});

test('every type and style has a name in both languages', () => {
  const src = fs.readFileSync(new URL('../src/lib/i18n.ts', import.meta.url), 'utf8');
  for (const t of Object.keys(GARMENT_SLOTS)) assert.equal(src.match(new RegExp(`\\b${t}: '`, 'g'))?.length >= 2, true, t);
});

test('each section offers its own styles; one chosen before stays', () => {
  assert.equal(stylesFor('menswear').length, 14);
  assert.equal(stylesFor('womenswear').length, 17);
  assert.equal(stylesFor('unisex').length, STYLES.length);
});

test('two cards of its own for every style of a section, with known pieces', () => {
  for (const fit of FITS) for (const s of stylesFor(fit)) assert.ok(CARDS.filter((c) => c.fits.includes(fit) && c.weights[s] === 1).length >= 2, `${s} / ${fit}`);
  for (const c of CARDS) {
    const slots = c.pieces.map(([t]) => GARMENT_SLOTS[t]);
    assert.ok(slots.every(Boolean) && new Set(slots).size === slots.length && slots.length >= 3 && slots.length <= 5, c.id);
    if (c.fits.includes('menswear')) assert.ok(c.pieces.every(([t]) => !womensOnly(t)), c.id);
  }
  for (const s of STYLES) for (const g of STYLE_PREVIEW[s].garments) assert.ok(GARMENT_SLOTS[g], g);
});

test('the opening shows every style, whatever is answered', () => {
  for (const fit of FITS)
    for (const answer of [() => 'yes', () => 'no', () => 'maybe']) {
      const all = play(fit, answer);
      assert.equal(new Set(all.map((a) => a.card.id)).size, QUIZ_LENGTH);
      const missing = stylesFor(fit).filter((s) => !all.slice(0, OPENING).some((a) => (a.card.weights[s] ?? 0) >= SHOWS));
      assert.deepEqual(missing, [], fit);
    }
});

test('someone who wears one style gets that style', () => {
  for (const fit of FITS)
    for (const s of stylesFor(fit)) {
      const answers = play(fit, (c) => ((c.weights[s] ?? 0) >= SHOWS ? 'yes' : 'no'));
      assert.equal(topStyles(toWeights(answers, stylesFor(fit)), stylesFor(fit))[0], s, `${s} / ${fit}`);
    }
});

test('every style is shown by a look of its own', () => {
  for (const fit of FITS) for (const s of stylesFor(fit)) assert.ok(styleLook(s, fit, STYLES), `${s} / ${fit}`);
  assert.equal(new Set(STYLES.map((s) => styleLook(s, 'unisex', STYLES))).size, STYLES.length);
  assert.ok(CARDS.every((c) => c.fits.every((f) => photoKey(c.id, f))));
});

test('try-on layers follow the basic type', () => {
  assert.equal(layerOf({ slot: 'top', type: 'cable_knit' }), 'mid');
  assert.equal(layerOf({ slot: 'top', type: 'waistcoat' }), 'mid');
  assert.equal(layerOf({ slot: 'top', type: 'henley' }), 'base');
});

test('every type has both layers of its photo, and every pattern layer belongs to a photographed type', () => {
  const files = new Set(fs.readdirSync(new URL('../assets/garments/', import.meta.url)));
  const photos = fs.readFileSync(new URL('../src/lib/garmentPhotos.ts', import.meta.url), 'utf8');
  const prints = fs.readFileSync(new URL('../src/lib/garmentPatterns.ts', import.meta.url), 'utf8');
  for (const t of Object.keys(GARMENT_SLOTS)) {
    assert.ok(photos.includes(`  ${t}: [require('../../assets/garments/${t}-cloth.webp'), require('../../assets/garments/${t}-light.webp')]`), t);
    assert.ok(files.delete(`${t}-cloth.webp`) && files.delete(`${t}-light.webp`), t);
  }
  for (const f of files) assert.ok(GARMENT_SLOTS[f.split('-')[0]] && prints.includes(`garments/${f}`), f);
});

test("the men's section lists no women's clothes for a wardrobe piece, but keeps the type the piece has", () => {
  const { wardrobeTypes } = quiz;
  const top = wardrobeTypes('top', 'menswear', null);
  for (const t of ['camisole', 'lace_cami', 'bodysuit', 'off_shoulder', 'ruffle_blouse', 'blouse', 'crop_tee']) assert.ok(!top.includes(t), t);
  for (const t of ['tshirt', 'knit', 'half_zip', 'sweater_vest', 'waistcoat']) assert.ok(top.includes(t), t);
  assert.deepEqual(wardrobeTypes('one_piece', 'menswear', null), []);
  assert.ok(wardrobeTypes('accessory', 'menswear', null).includes('necklace') && wardrobeTypes('accessory', 'menswear', null).includes('bag'));
  assert.deepEqual(wardrobeTypes('one_piece', 'menswear', 'overalls'), ['overalls']);
  assert.equal(wardrobeTypes('top', 'menswear', 'blouse')[0], 'blouse');
  assert.deepEqual(wardrobeTypes('top', 'menswear', 'boots'), top);
  for (const fit of ['womenswear', 'unisex']) {
    const all = wardrobeTypes('top', fit, 'half_zip');
    assert.equal(all[0], 'half_zip');
    assert.equal(all.length, Object.values(GARMENT_SLOTS).filter((s) => s === 'top').length);
  }
});
