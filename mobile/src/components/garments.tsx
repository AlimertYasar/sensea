import React, { memo, useId } from 'react';
import Svg, { Defs, Ellipse, LinearGradient, Path, RadialGradient, Stop } from 'react-native-svg';

import { luminance, shade, tint } from '@/lib/theme';

// Flat-lay garment drawings on a 100x100 canvas, lit from above.
// Each piece: a top-lit gradient body, a soft highlight, a tonal edge, a few folds and seams, a contact shadow.
// Every colour is derived from the piece's own colour, so any colour reads on a dark or a light tray.

const METAL = '#C9A15A';
const METAL_HI = '#F2DDB0';

type Helpers = ReturnType<typeof helpers>;
type Shape = {
  body: string;
  /** drawn behind the body in a darker tone (hood, bag handle, heel post) */
  back?: string;
  /** a separate part in a lighter tone (shoe sole, cap brim) */
  sole?: string;
  /** y of the contact shadow; defaults to the lower edge of the piece */
  foot?: number;
  /** wide, low pieces get a wider, flatter shadow */
  flat?: boolean;
  d: (p: Helpers) => React.ReactNode[];
};

// shared silhouettes
const LONG = 'M36 14 L44 11 C46 16.5 54 16.5 56 11 L64 14 C70 16 76 19 79 25 C83 36 87 55 89 69 C89 71 88 72 86 72.5 L81 73.5 C79 74 78 73 77.5 71 L72 42 L71 87 C71 88.5 69.5 89.5 68 89.5 L32 89.5 C30.5 89.5 29 88.5 29 87 L28 42 L22.5 71 C22 73 21 74 19 73.5 L14 72.5 C12 72 11 71 11 69 C13 55 17 36 21 25 C24 19 30 16 36 14 Z';
const TEE = 'M36 14 L44 11 C46 16.5 54 16.5 56 11 L64 14 L84 27 C86 28.2 86.4 30.2 85.3 32 L79.3 42.6 C78.3 44.5 76.2 45 74.5 43.8 L71 41.2 L71.5 86.5 C71.5 88.2 70.2 89.5 68.5 89.5 L31.5 89.5 C29.8 89.5 28.5 88.2 28.5 86.5 L29 41.2 L25.5 43.8 C23.8 45 21.7 44.5 20.7 42.6 L14.7 32 C13.6 30.2 14 28.2 16 27 Z';
const LEGS = 'M30 8 L70 8 C71.2 8 72 8.8 72.1 10 L76 89.5 C76.1 91.4 74.8 93 72.9 93 L57.6 93 C56 93 54.8 91.8 54.7 90.3 L50.2 36 L45.3 90.3 C45.2 91.8 44 93 42.4 93 L27.1 93 C25.2 93 23.9 91.4 24 89.5 L27.9 10 C28 8.8 28.8 8 30 8 Z';
const SHORTS = 'M28 18 L72 18 C73.2 18 74 18.8 74.1 20 L77.5 63 C77.6 64.8 76.3 66.3 74.5 66.4 L57.5 67.2 C55.9 67.3 54.6 66.1 54.4 64.6 L50.2 40 L45.6 64.6 C45.4 66.1 44.1 67.3 42.5 67.2 L25.5 66.4 C23.7 66.3 22.4 64.8 22.5 63 L25.9 20 C26 18.8 26.8 18 28 18 Z';
const CUFFS = (p: Helpers) => [p.band('M13.5 68.5 L21.5 70', 4), p.band('M86.5 68.5 L78.5 70', 4)];

const S: Record<string, Shape> = {
  // ---- tops
  tshirt: { body: TEE, d: (p) => [p.seam('M44 11 C46 18.5 54 18.5 56 11'), p.fold('M36 58 C44 62 56 61 64 56'), p.fold('M33 76 C40 74 46 76 50 79'), p.seam('M24.5 43 L20 35', 0.5), p.seam('M75.5 43 L80 35', 0.5)] },
  longsleeve: { body: LONG, d: (p) => [p.seam('M44 11 C46 18.5 54 18.5 56 11'), p.seam('M30 84.5 L70 84.5'), p.seam('M14 67 L22 68.6'), p.seam('M86 67 L78 68.6'), p.fold('M35 56 C43 60 57 59 65 54'), p.fold('M80 40 C82 48 84 56 85 62')] },
  knit: { body: LONG, d: (p) => [p.band('M42.5 11.5 C45.5 20 54.5 20 57.5 11.5', 3), p.band('M30 85.5 L70 85.5', 5), ...CUFFS(p), ...[38, 44, 50, 56, 62].map((x) => p.rib(`M${x} 24 C${x - 1} 46 ${x + 1} 64 ${x} 82`))] },
  shirt: { body: LONG, d: (p) => [p.panel('M44 11 L50 23 L56 11 L54.5 7.5 L45.5 7.5 Z'), p.seam('M50 23 L50 89.5'), ...[33, 46, 59, 72, 84].map((y) => p.button(53, y)), p.seam('M57.5 32 L66 32 L66 41.5 C63 43 60.5 43 57.5 41.5 Z'), p.seam('M13.5 66.5 L22 68.2'), p.seam('M86.5 66.5 L78 68.2'), p.fold('M33 60 C40 63 46 62 48 60')] },
  polo: { body: TEE, d: (p) => [p.panel('M44 11 L50 18.5 L46.5 23 L38.5 14.5 Z'), p.panel('M56 11 L50 18.5 L53.5 23 L61.5 14.5 Z'), p.seam('M48 19 L48 34 L52 34 L52 19'), p.button(50, 25), p.button(50, 30.5), p.band('M84.4 33 L79 42.2', 3), p.band('M15.6 33 L21 42.2', 3), p.fold('M36 60 C44 63 56 62 64 58'), p.fold('M34 77 C40 75 46 77 50 80')] },
  blouse: {
    body: 'M37 13 C42 15 46 18 50 21 C54 18 58 15 63 13 C70 15 76 19 80 26 C84 36 86 46 86.5 52 C86.6 54 85.5 55 84 55.3 L79 56 C77.5 56.2 76.5 55.3 76.2 54 L72 40 C71 52 72 68 74 84 C74.3 86.5 72.8 88.5 70.5 88.8 C57 90.5 43 90.5 29.5 88.8 C27.2 88.5 25.7 86.5 26 84 C28 68 29 52 28 40 L23.8 54 C23.5 55.3 22.5 56.2 21 56 L16 55.3 C14.5 55 13.4 54 13.5 52 C14 46 16 36 20 26 C24 19 30 15 37 13 Z',
    d: (p) => [p.seam('M37 13 C42 16.5 46 19.5 50 23.5 C54 19.5 58 16.5 63 13'), p.panel('M50 23 C46 24.5 43.5 28.5 45.5 31 C47.5 30.5 49 27.5 50 24.5 C51 27.5 52.5 30.5 54.5 31 C56.5 28.5 54 24.5 50 23 Z'), p.cord('M49.2 28 L46.5 38'), p.cord('M50.8 28 L53.5 38'), p.band('M14.2 51.8 L22.8 53.2', 3), p.band('M85.8 51.8 L77.2 53.2', 3), p.fold('M18 44 C19 47 20 49 21 51'), p.fold('M82 44 C81 47 80 49 79 51'), p.fold('M36 56 C42 59 58 59 64 55'), p.fold('M40 64 C39 72 38 80 37 87'), p.fold('M60 64 C61 72 62 80 63 87')],
  },
  tank: {
    body: 'M37 10 L42 10 C43 22 57 22 58 10 L63 10 C63.5 18 66 24 71 27 C72 28 72.5 29 72.5 30.5 L72 86.5 C72 88.2 70.7 89.5 69 89.5 L31 89.5 C29.3 89.5 28 88.2 28 86.5 L27.5 30.5 C27.5 29 28 28 29 27 C34 24 36.5 18 37 10 Z',
    d: (p) => [p.seam('M42.8 11 C44 23.5 56 23.5 57.2 11'), p.seam('M37.8 11 C37.2 19 34.5 25 29.5 28.2'), p.seam('M62.2 11 C62.8 19 65.5 25 70.5 28.2'), p.band('M28.5 85.5 L71.5 85.5', 4), p.fold('M35 52 C43 56 57 55 65 50'), p.fold('M34 72 C41 70 46 72 50 75')],
  },
  hoodie: { body: LONG, back: 'M35.5 18 C33 2 67 2 64.5 18 L60 14 C57 9 43 9 40 14 Z', d: (p) => [p.panel('M40 14 C42 24 58 24 60 14 C56 18 44 18 40 14 Z'), p.cord('M46 21 L45 36'), p.cord('M54 21 L55 36'), p.seam('M36 60 L64 60 L68 78 L32 78 Z'), p.band('M30 85.5 L70 85.5', 4.5), ...CUFFS(p)] },
  // ---- outerwear
  cardigan: { body: LONG, d: (p) => [p.seam('M44 11 L50 36 L56 11'), p.band('M50 36 L50 89', 3.5), ...[44, 56, 68, 80].map((y) => p.button(50, y)), p.seam('M33 64 L43 64 L43 75 C40 76.5 36 76.5 33 75 Z'), p.seam('M57 64 L67 64 L67 75 C64 76.5 60 76.5 57 75 Z'), p.band('M30 85.5 L70 85.5', 4.5), ...CUFFS(p), p.rib('M38 24 C37 38 38 50 38 60'), p.rib('M62 24 C63 38 62 50 62 60')] },
  jacket: { body: LONG, d: (p) => [p.panel('M42 9 L50 15 L58 9 L58 14 L50 19 L42 14 Z'), p.zip('M50 19 L50 89.5'), p.seam('M33 58 L42 66'), p.seam('M67 58 L58 66'), p.band('M29.5 85.5 L70.5 85.5', 3.5), p.fold('M80 38 C82 47 84 55 85 62')] },
  blazer: { body: LONG, d: (p) => [p.panel('M44 11 L50 52 L39 30 L42 24 L38 18 Z'), p.panel('M56 11 L50 52 L61 30 L58 24 L62 18 Z'), p.button(50, 60), p.seam('M33 70 L44 70'), p.seam('M56 70 L67 70'), p.seam('M57 33 L65 33'), p.fold('M80 40 C82 48 84 56 85 62')] },
  coat: { foot: 98.5, body: 'M36 12 L44 9 C46 14 54 14 56 9 L64 12 C70 14 76 18 79 24 C83 36 87 55 89 70 C89 72 88 73 86 73.5 L81 74.5 C79 75 78 74 77.5 72 L73 44 L74 93 C74 94.5 72.5 95.5 71 95.5 L29 95.5 C27.5 95.5 26 94.5 26 93 L27 44 L22.5 72 C22 74 21 75 19 74.5 L14 73.5 C12 73 11 72 11 70 C13 55 17 36 21 24 C24 18 30 14 36 12 Z', d: (p) => [p.panel('M44 9 L50 40 L36 24 L40 17 Z'), p.panel('M56 9 L50 40 L64 24 L60 17 Z'), p.seam('M50 40 L50 95.5'), ...[48, 62, 76].map((y) => p.button(44.5, y)), ...[48, 62, 76].map((y) => p.button(55.5, y)), p.seam('M30 66 L40 66'), p.seam('M60 66 L70 66'), p.fold('M80 40 C82 49 84 57 85 64')] },
  puffer: { body: 'M35 13 L42 8 L58 8 L65 13 C71 15 77 19 80 25 C84 37 88 55 89.5 68 C89.6 70.3 88.4 71.7 86.4 72 L80.5 73 C78.6 73.3 77.4 72.2 77 70.4 L73 44 L73.5 86 C73.5 88.5 71.5 90 69 90 L31 90 C28.5 90 26.5 88.5 26.5 86 L27 44 L23 70.4 C22.6 72.2 21.4 73.3 19.5 73 L13.6 72 C11.6 71.7 10.4 70.3 10.5 68 C12 55 16 37 20 25 C23 19 29 15 35 13 Z', d: (p) => [p.panel('M42 8 L58 8 L58 15 L42 15 Z'), p.zip('M50 15 L50 90'), ...[28, 42, 56, 70, 83].map((y) => p.quilt(`M27.5 ${y} C38 ${y + 2.5} 62 ${y + 2.5} 72.5 ${y}`)), p.quilt('M20 40 C17 41 16 42 15 43'), p.quilt('M80 40 C83 41 84 42 85 43'), p.quilt('M17.5 55 C15 56 14 57 13 58'), p.quilt('M82.5 55 C85 56 86 57 87 58')] },
  // ---- bottoms
  jeans: { body: LEGS, d: (p) => [p.band('M28 13.5 L72 13.5', 5), p.seam('M50.2 16 L50.2 34 C50.2 36 49 37 47 36'), p.seam('M30 16 C32 24 38 26 42 24'), p.seam('M70 16 C68 24 62 26 58 24'), p.rivet(31, 16.5), p.rivet(69, 16.5), p.button(50, 13.5), p.seam('M25.5 87 L46 87'), p.seam('M54.5 87 L75 87'), p.fold('M35 50 C38 54 37 60 39 64'), p.fold('M64 50 C61 54 63 60 61 64')] },
  trousers: { body: LEGS, d: (p) => [p.band('M28 13.5 L72 13.5', 5), p.seam('M50.2 16 L50.2 32'), p.crease('M37 16 L35.5 92'), p.crease('M63 16 L64.5 92'), p.seam('M31 17 L34 30'), p.seam('M69 17 L66 30'), p.button(50, 13.5)] },
  joggers: {
    body: 'M30 8 L70 8 C71.2 8 72 8.8 72.1 10 L74.5 80 C74.6 82 74 84 73 86 L72.5 90 C72.3 91.7 71 93 69.3 93 L58.7 93 C57 93 55.8 91.8 55.6 90.2 L55 86 C54 84 53.4 82 53.2 80 L50.2 36 L46.8 80 C46.6 82 46 84 45 86 L44.4 90.2 C44.2 91.8 43 93 41.3 93 L30.7 93 C29 93 27.7 91.7 27.5 90 L27 86 C26 84 25.4 82 25.5 80 L27.9 10 C28 8.8 28.8 8 30 8 Z',
    d: (p) => [p.band('M28 13.5 L72 13.5', 5), p.cord('M47.5 16 C47 21 46 25 44.5 29'), p.cord('M52.5 16 C53 21 54 25 55.5 29'), p.seam('M30.5 17 C32 24 36 27 40 27'), p.seam('M69.5 17 C68 24 64 27 60 27'), p.band('M27.6 89 L44.4 89', 4), p.band('M55.6 89 L72.4 89', 4), p.fold('M31 76 C35 78.5 40 78.5 44.5 76'), p.fold('M55.5 76 C60 78.5 65 78.5 69 76'), p.fold('M36 46 C38 52 37 58 38 64'), p.fold('M64 46 C62 52 63 58 62 64')],
  },
  shorts: { foot: 70, body: SHORTS, d: (p) => [p.band('M26 23 L74 23', 5), p.seam('M50.2 26 L50.2 38'), p.seam('M31 26 C33 32 38 34 41 32'), p.seam('M69 26 C67 32 62 34 59 32'), p.seam('M23.5 61 L45 62'), p.seam('M55 62 L76.5 61')] },
  skirt: { body: 'M34 12 L66 12 C67.2 12 68.2 12.9 68.4 14 L80 84 C80.4 86 79.3 87.6 77.3 87.9 C59 90.4 41 90.4 22.7 87.9 C20.7 87.6 19.6 86 20 84 L31.6 14 C31.8 12.9 32.8 12 34 12 Z', d: (p) => [p.band('M32.5 17 L67.5 17', 5), p.fold('M42 22 C40 44 37 66 33 86'), p.fold('M58 22 C60 44 63 66 67 86'), p.fold('M50 22 L50 88')] },
  dress: { body: 'M40 8 C42 13.5 58 13.5 60 8 L66 10 C66 18 68 26 70 32 L82 86 C82.4 88 81.4 89.6 79.4 89.8 C60 92.2 40 92.2 20.6 89.8 C18.6 89.6 17.6 88 18 86 L30 32 C32 26 34 18 34 10 Z', d: (p) => [p.seam('M40 8 C42 15 58 15 60 8'), p.seam('M30.5 34 C44 37 56 37 69.5 34'), p.fold('M41 40 C38 58 34 74 30 88'), p.fold('M59 40 C62 58 66 74 70 88'), p.fold('M50 40 L50 90')] },
  // ---- shoes
  sneakers: { flat: true, body: 'M9 61 C9 55 11 50 15 48.5 L31 44.5 C37 43.5 41 40.5 45 36.5 L52.5 32.5 C56.5 31.3 60.5 33 63.5 37 C68.5 44 76.5 48 86.5 51 C91 52.4 93 55.8 93 59.8 L93 63 L9 65 Z', sole: 'M7.5 63.5 L94 61.5 C95 61.5 95.6 62.3 95.5 63.3 L95 68.5 C94.9 70.5 93.4 71.8 91.5 71.8 L10.5 72.4 C8.6 72.4 7.2 71.2 7.1 69.4 Z', d: (p) => [p.seam('M7.5 66.8 L95.3 65'), p.seam('M64 40 C70 47 79 51 89 54'), ...[0, 1, 2, 3].map((i) => p.lace(`M${47 + i * 4.2} ${38.5 + i * 1.6} L${53.5 + i * 4.2} ${44 + i * 1.6}`)), p.seam('M15 49 C22 53 24 58 24 64'), p.panel('M30 50 C38 49 44 52 47 56 L40 58 C37 55 34 53 30 50 Z')] },
  boots: { flat: true, foot: 78, body: 'M30 14 L56 14 C57.1 14 58 14.9 58 16 L59 46 C66 50 78 53 86 56 C90.8 57.8 93 61 93 65 L93 68 L22 69 L24 18 C24.2 15.8 27.6 14 30 14 Z', sole: 'M20.5 67.5 L94 66.5 C95 66.5 95.6 67.3 95.5 68.3 L95 73 C94.9 74.8 93.5 76 91.8 76 L23 76.5 C21.3 76.5 20 75.3 19.9 73.6 Z', d: (p) => [p.seam('M20.3 70.8 L95.3 69.8'), p.panel('M24.2 16 L30 16 L30 30 L24 30 Z'), ...[22, 28, 34, 40].map((y) => p.lace(`M50 ${y} L57 ${y + 2}`)), p.seam('M58.5 46 C64 52 74 55 84 58')] },
  loafers: { flat: true, body: 'M10 61.5 C12 55 20 51 30 50 L60 49 C72 49 84 53 90 58 C92.8 60.2 93 62.8 92 65 L10 66.5 Z', sole: 'M8.5 65 L93 63.5 C94 63.5 94.6 64.3 94.5 65.3 L94.1 68.3 C94 69.8 92.8 70.8 91.3 70.8 L11 71.3 C9.5 71.3 8.3 70.3 8.2 68.8 Z', d: (p) => [p.seam('M52 50 C58 47 72 48 80 52 C76 58 60 58 52 50 Z'), p.panel('M57 53.5 L74 53.5 L72.5 57 L58.5 57 Z'), p.seam('M12 62 C30 58 46 56 60 56')] },
  heels: {
    flat: true,
    foot: 79,
    body: 'M9 67 C9 62 12 59.5 17 59 C30 58 41 55.5 50 50.5 L58 44.5 C61 42 64 40.5 68 40 L84 39 C86.5 38.9 88 40.5 88 43 L89 56 C74 56.5 62 59.5 50 63.5 C38 67.5 24 68.5 9 67 Z',
    back: 'M79 60 L88.5 59 L86.6 77 C86.5 78 85.7 78.6 84.7 78.6 L83 78.6 C82 78.6 81.3 78 81.1 77 Z',
    sole: 'M8 67 C24 68 38 67 50 63 C62 59 74 56 89 55.5 C90.5 55.5 91.3 56.5 91 58 L90.6 59.6 C90.3 60.8 89.3 61.5 88 61.5 C76 62 64 65 52 69 C40 72.5 24 73 10 72 C8.6 71.9 7.6 70.8 7.7 69.4 Z',
    d: (p) => [p.hole('M54 48 C60 44 64 42.5 68 42.3 L84 41.8 C85.5 41.8 86 42.5 86 43.5 L86 45.5 C78 45.5 68 46.5 60 48.8 C58 49.3 56 49.3 54 48 Z'), p.seam('M13 64.5 C27 63 40 59.5 50 54'), p.fold('M20 61 C28 60 34 59 40 57')],
  },
  sandals: {
    flat: true,
    foot: 74,
    body: 'M18 62.5 C20 54 32 52 40 56 L42 62 L36.5 62 C34.5 58.5 26.5 58 23.5 62.3 Z M58 61.5 C58 50 66 44 76 44 C84 44 88 50 88 61 L83 61 C83 53 80 49 76 49 C69 49 63 53 63 61.3 Z M45 61.8 L59.5 50.5 L63 53.5 L51.5 61.7 Z',
    sole: 'M8 66 C8 63.5 10 62.3 13.5 62.2 L88 60.5 C91.5 60.5 93.5 62 93.5 64.5 L93.3 68 C93.2 70 91.8 71.3 89.8 71.3 L11.5 72 C9.5 72 8.1 70.7 8 68.7 Z',
    d: (p) => [p.seam('M8.2 66.8 L93.4 65'), p.rivet(85.5, 52), p.seam('M20.5 60 C23 55.5 31 54.5 37.5 57.5', 0.5), p.seam('M60.5 59 C61 52 67 46.5 76 46.5 C82 46.5 85.5 51 85.5 59', 0.5)],
  },
  // ---- accessories
  bag: { foot: 93, body: 'M22 40 L78 40 C80 40 81.2 41.2 81.5 43 L85 86 C85.3 88.5 83.5 90 81 90 L19 90 C16.5 90 14.7 88.5 15 86 L18.5 43 C18.8 41.2 20 40 22 40 Z', back: 'M33 42 C33 16 67 16 67 42 L63 42 C63 22 37 22 37 42 Z', d: (p) => [p.seam('M19 48 L81 48'), p.panel('M44 52 L56 52 L56 58 C54 60 46 60 44 58 Z'), p.fold('M30 60 C29 70 29 78 30 86'), p.fold('M70 60 C71 70 71 78 70 86')] },
  cap: { flat: true, body: 'M18 60 C18 38 34 26 52 26 C70 26 84 38 84 58 L84 62 L18 62 Z', sole: 'M50 59 L91 59 C95 59 96.5 62.5 93.5 65 C86 70.5 70 70.5 50 66 Z', d: (p) => [p.seam('M51 27 C46 36 44 48 44 61'), p.seam('M52 27 C62 36 68 48 70 61'), p.button(52, 27), p.band('M18.5 60 L84 60', 3)] },
  beanie: {
    foot: 78.5,
    body: 'M20 64 C20 38 34 22 50 22 C66 22 80 38 80 64 Z',
    d: (p) => [...[30, 40, 50, 60, 70].map((x) => p.rib(`M${x} ${x === 50 ? 24 : 30} C${x + (x - 50) * 0.12} 42 ${x + (x - 50) * 0.18} 52 ${x + (x - 50) * 0.2} 61`)), p.panel('M17 60 L83 60 C84.7 60 86 61.3 86 63 L86 73 C86 74.7 84.7 76 83 76 L17 76 C15.3 76 14 74.7 14 73 L14 63 C14 61.3 15.3 60 17 60 Z'), ...[20, 26, 32, 38, 44, 50, 56, 62, 68, 74, 80].map((x) => p.rib(`M${x} 61.5 L${x} 74.5`)), p.fold('M16 68 C34 70 66 70 84 68')],
  },
  scarf: { foot: 97, body: 'M27 14 C38 6 62 6 73 14 C74 16 73 19 71 21 C60 16 40 16 29 21 C27 19 26 16 27 14 Z', back: 'M34 19 L47 21 L45.5 88 C45.4 89.6 44.2 90.6 42.6 90.6 L35.5 90.4 C33.9 90.3 32.8 89.1 32.9 87.5 Z', d: (p) => [p.panel('M50 21 L63 18.5 L67 80 C67.1 81.6 66 82.8 64.4 82.9 L57.2 83.3 C55.6 83.4 54.4 82.3 54.3 80.7 Z'), p.fold('M36 34 L45 35'), p.fold('M35 52 L45 53'), p.fold('M53 40 L64 38'), p.fold('M55 60 L66 58'), ...[35, 38, 41, 44].map((x) => p.cord(`M${x} 90.5 L${x} 95`)), ...[57, 60, 63, 66].map((x) => p.cord(`M${x} 83 L${x - 0.3} 87.5`))] },
  watch: {
    foot: 94,
    body: 'M42 8 L58 8 C59.1 8 60 8.9 60 10 L60 90 C60 91.1 59.1 92 58 92 L42 92 C40.9 92 40 91.1 40 90 L40 10 C40 8.9 40.9 8 42 8 Z',
    d: (p) => [p.seam('M42.5 10 L42.5 33'), p.seam('M57.5 10 L57.5 33'), p.seam('M42.5 67 L42.5 90'), p.seam('M57.5 67 L57.5 90'), ...[74, 80, 86].map((y) => p.hole(`M48.8 ${y} C48.8 ${y - 0.7} 49.3 ${y - 1.2} 50 ${y - 1.2} C50.7 ${y - 1.2} 51.2 ${y - 0.7} 51.2 ${y} C51.2 ${y + 0.7} 50.7 ${y + 1.2} 50 ${y + 1.2} C49.3 ${y + 1.2} 48.8 ${y + 0.7} 48.8 ${y} Z`)), p.metal('M33 50 C33 40.6 40.6 33 50 33 C59.4 33 67 40.6 67 50 C67 59.4 59.4 67 50 67 C40.6 67 33 59.4 33 50 Z'), p.metal('M67 47.5 L70 47.5 C70.6 47.5 71 47.9 71 48.5 L71 51.5 C71 52.1 70.6 52.5 70 52.5 L67 52.5 Z'), p.face('M36.5 50 C36.5 42.5 42.5 36.5 50 36.5 C57.5 36.5 63.5 42.5 63.5 50 C63.5 57.5 57.5 63.5 50 63.5 C42.5 63.5 36.5 57.5 36.5 50 Z'), p.hand('M50 50 L50 40.5'), p.hand('M50 50 L56.5 53.5'), ...[[50, 39], [61, 50], [50, 61], [39, 50]].map(([x, y]) => p.tick(x, y))],
  },
  sunglasses: {
    flat: true,
    foot: 67,
    body: 'M10 42 C10 39.5 12 38 15 38 L42 38 C45 38 46.6 40 46.1 43 L44.2 54 C43.2 59 39 62 33 62 L24 62 C17 62 13 58 12 53 Z M90 42 C90 39.5 88 38 85 38 L58 38 C55 38 53.4 40 53.9 43 L55.8 54 C56.8 59 61 62 67 62 L76 62 C83 62 87 58 88 53 Z',
    back: 'M10.5 40 L4 38.5 L4.6 36.5 L11 38 Z M89.5 40 L96 38.5 L95.4 36.5 L89 38 Z',
    d: (p) => [p.lens('M13.5 42.5 C13.5 41.4 14.4 40.6 15.5 40.6 L41.6 40.6 C43 40.6 43.8 41.6 43.6 43 L41.8 53.4 C41 57 38 59.4 33.2 59.4 L24.2 59.4 C18.8 59.4 15.8 56.6 15 52.6 Z'), p.lens('M86.5 42.5 C86.5 41.4 85.6 40.6 84.5 40.6 L58.4 40.6 C57 40.6 56.2 41.6 56.4 43 L58.2 53.4 C59 57 62 59.4 66.8 59.4 L75.8 59.4 C81.2 59.4 84.2 56.6 85 52.6 Z'), p.bridge('M46 43.5 C48 40.5 52 40.5 54 43.5'), p.button(12.5, 41), p.button(87.5, 41)],
  },
  belt: {
    flat: true,
    foot: 66,
    body: 'M38 46 L90 46 C92.5 46 94.5 48 94.5 52 C94.5 56 92.5 58 90 58 L38 58 Z M8 46 L20 46 L20 58 L8 58 C6.9 58 6 57.1 6 56 L6 48 C6 46.9 6.9 46 8 46 Z',
    d: (p) => [p.seam('M38 48.4 L90 48.4'), p.seam('M38 55.6 L90 55.6'), p.seam('M8 48.4 L20 48.4'), p.seam('M8 55.6 L20 55.6'), ...[58, 65, 72].map((x) => p.hole(`M${x - 1.2} 52 C${x - 1.2} 51.3 ${x - 0.7} 50.8 ${x} 50.8 C${x + 0.7} 50.8 ${x + 1.2} 51.3 ${x + 1.2} 52 C${x + 1.2} 52.7 ${x + 0.7} 53.2 ${x} 53.2 C${x - 0.7} 53.2 ${x - 1.2} 52.7 ${x - 1.2} 52 Z`)), p.panel('M38 44.5 L44 44.5 L44 59.5 L38 59.5 Z'), p.buckle('M22 41.5 L34 41.5 C35.4 41.5 36.5 42.6 36.5 44 L36.5 60 C36.5 61.4 35.4 62.5 34 62.5 L22 62.5 C20.6 62.5 19.5 61.4 19.5 60 L19.5 44 C19.5 42.6 20.6 41.5 22 41.5 Z'), p.prong('M21 52 L37 52')],
  },
  necklace: {
    foot: 88,
    body: 'M50 61 C55 61 58.5 65 58.5 69.5 C58.5 75.5 50 82.5 50 82.5 C50 82.5 41.5 75.5 41.5 69.5 C41.5 65 45 61 50 61 Z',
    d: (p) => [p.chain('M22 12 C22 38 36 56 50 60.5 C64 56 78 38 78 12'), p.metal('M48 57.5 L52 57.5 L52 61.5 L48 61.5 Z'), p.fold('M46 67 C47 72 48.5 75 50 77')],
  },
};

function helpers(n: string, color: string, edge: string, dark: boolean, light: boolean) {
  const P = (props: React.ComponentProps<typeof Path>) => <Path {...props} />;
  const seamInk = dark ? tint(color, 0.3) : shade(color, 0.32);
  return {
    seam: (d: string, w = 0.7) => P({ d, fill: 'none', stroke: seamInk, strokeWidth: w, strokeLinecap: 'round', strokeLinejoin: 'round', opacity: 0.9 }),
    fold: (d: string) => (
      <>
        {P({ d, fill: 'none', stroke: shade(color, 0.35), strokeWidth: 1.6, strokeLinecap: 'round', opacity: 0.22 })}
        {P({ d, fill: 'none', stroke: tint(color, 0.5), strokeWidth: 0.6, strokeLinecap: 'round', opacity: 0.35, transform: 'translate(-0.9 -0.6)' })}
      </>
    ),
    crease: (d: string) => (
      <>
        {P({ d, fill: 'none', stroke: tint(color, 0.35), strokeWidth: 0.6, opacity: 0.6 })}
        {P({ d, fill: 'none', stroke: shade(color, 0.3), strokeWidth: 0.8, opacity: 0.4, transform: 'translate(0.8 0)' })}
      </>
    ),
    band: (d: string, w: number) => (
      <>
        {P({ d, fill: 'none', stroke: shade(color, 0.12), strokeWidth: w, strokeLinecap: 'butt' })}
        {P({ d, fill: 'none', stroke: dark ? tint(color, 0.25) : shade(color, 0.28), strokeWidth: 0.5, strokeDasharray: '0.8 1.4', opacity: 0.7 })}
      </>
    ),
    rib: (d: string) => (
      <>
        {P({ d, fill: 'none', stroke: shade(color, 0.25), strokeWidth: 1.2, opacity: 0.18 })}
        {P({ d, fill: 'none', stroke: tint(color, 0.4), strokeWidth: 0.5, opacity: 0.3, transform: 'translate(-1 0)' })}
      </>
    ),
    panel: (d: string) => (
      <>
        {P({ d, fill: `url(#${n}b)`, stroke: edge, strokeWidth: 0.7, strokeLinejoin: 'round' })}
        {P({ d, fill: tint(color, 0.15), opacity: 0.35 })}
      </>
    ),
    /** an opening into the piece (shoe mouth, strap hole) */
    hole: (d: string) => P({ d, fill: shade(color, dark ? 0.5 : 0.42), stroke: edge, strokeWidth: 0.5 }),
    button: (x: number, y: number) => (
      <>
        <Ellipse cx={x} cy={y} rx={1.6} ry={1.6} fill={shade(color, 0.35)} />
        <Ellipse cx={x - 0.4} cy={y - 0.4} rx={0.6} ry={0.6} fill={tint(color, 0.6)} opacity={0.8} />
      </>
    ),
    rivet: (x: number, y: number) => (
      <>
        <Ellipse cx={x} cy={y} rx={1.1} ry={1.1} fill={METAL} />
        <Ellipse cx={x - 0.3} cy={y - 0.3} rx={0.4} ry={0.4} fill={METAL_HI} />
      </>
    ),
    zip: (d: string) => (
      <>
        {P({ d, fill: 'none', stroke: shade(color, 0.35), strokeWidth: 1.8 })}
        {P({ d, fill: 'none', stroke: tint(color, 0.55), strokeWidth: 0.7, strokeDasharray: '0.9 0.9' })}
      </>
    ),
    cord: (d: string) => P({ d, fill: 'none', stroke: tint(color, 0.55), strokeWidth: 1.1, strokeLinecap: 'round' }),
    lace: (d: string) => P({ d, fill: 'none', stroke: light ? shade(color, 0.25) : tint(color, 0.7), strokeWidth: 1.3, strokeLinecap: 'round' }),
    quilt: (d: string) => (
      <>
        {P({ d, fill: 'none', stroke: shade(color, 0.32), strokeWidth: 0.8, opacity: 0.7 })}
        {P({ d, fill: 'none', stroke: tint(color, 0.45), strokeWidth: 1.6, opacity: 0.18, transform: 'translate(0 -2.2)' })}
      </>
    ),
    // hardware: a warm metal, lit from above like the cloth
    metal: (d: string) => P({ d, fill: `url(#${n}m)`, stroke: shade(METAL, 0.35), strokeWidth: 0.6, strokeLinejoin: 'round' }),
    buckle: (d: string) => (
      <>
        {P({ d, fill: 'none', stroke: shade(METAL, 0.3), strokeWidth: 2.6 })}
        {P({ d, fill: 'none', stroke: METAL, strokeWidth: 1.8 })}
        {P({ d, fill: 'none', stroke: METAL_HI, strokeWidth: 0.5, opacity: 0.8, transform: 'translate(-0.4 -0.4)' })}
      </>
    ),
    prong: (d: string) => P({ d, fill: 'none', stroke: METAL, strokeWidth: 1.2, strokeLinecap: 'round' }),
    chain: (d: string) => (
      <>
        {P({ d, fill: 'none', stroke: shade(METAL, 0.35), strokeWidth: 2 })}
        {P({ d, fill: 'none', stroke: METAL_HI, strokeWidth: 1, strokeDasharray: '1.6 1.1' })}
      </>
    ),
    face: (d: string) => P({ d, fill: tint(color, dark ? 0.85 : 0.9), stroke: shade(METAL, 0.2), strokeWidth: 0.5 }),
    hand: (d: string) => P({ d, fill: 'none', stroke: shade(color, dark ? 0 : 0.5), strokeWidth: 1, strokeLinecap: 'round' }),
    tick: (x: number, y: number) => <Ellipse cx={x} cy={y} rx={0.7} ry={0.7} fill={shade(color, dark ? 0 : 0.4)} />,
    // smoked lenses with a glare
    lens: (d: string) => (
      <>
        {P({ d, fill: `url(#${n}l)` })}
        {P({ d, fill: 'none', stroke: '#FFFFFF', strokeWidth: 0.6, opacity: 0.18, transform: 'translate(0.6 0.6)' })}
      </>
    ),
    bridge: (d: string) => (
      <>
        {P({ d, fill: 'none', stroke: edge, strokeWidth: 2.4, strokeLinecap: 'round' })}
        {P({ d, fill: 'none', stroke: color, strokeWidth: 1.4, strokeLinecap: 'round' })}
      </>
    ),
  };
}

function hex6(c: string) {
  if (/^#[0-9a-f]{6}$/i.test(c)) return c;
  if (/^#[0-9a-f]{3}$/i.test(c)) return `#${c[1]}${c[1]}${c[2]}${c[2]}${c[3]}${c[3]}`;
  return '#8A8A8A';
}

type GarmentProps = {
  type: string;
  color: string;
  size?: number;
  /** crop the empty margin around the piece (trays) */
  tight?: boolean;
};

function GarmentImpl({ type, color: raw, size = 64, tight }: GarmentProps) {
  const n = `g${useId().replace(/[^a-z0-9]/gi, '')}`;
  const g = S[type] ?? S.tshirt;
  const color = hex6(raw);
  const lum = luminance(color);
  const dark = lum < 0.06;
  const light = lum > 0.7;
  const edge = dark ? tint(color, 0.28) : shade(color, light ? 0.22 : 0.3);
  const p = helpers(n, color, edge, dark, light);
  const soleColour = type === 'cap' ? color : type === 'sandals' ? shade(color, light ? 0.18 : 0.08) : tint(color, light ? 0 : 0.78);
  const shadowY = g.foot ?? (g.flat ? (g.sole ? 74 : 66) : 92.5);
  return (
    <Svg width={size} height={size} viewBox={tight ? '4 2 92 98' : '0 0 100 100'}>
      <Defs>
        <LinearGradient id={`${n}b`} x1="0" y1="0" x2="0" y2="1">
          <Stop offset="0" stopColor={tint(color, 0.14)} />
          <Stop offset="0.55" stopColor={color} />
          <Stop offset="1" stopColor={shade(color, 0.18)} />
        </LinearGradient>
        <RadialGradient id={`${n}h`} cx="0.48" cy="0.16" r="0.62">
          <Stop offset="0" stopColor="#FFFFFF" stopOpacity={dark ? 0.16 : 0.26} />
          <Stop offset="1" stopColor="#FFFFFF" stopOpacity={0} />
        </RadialGradient>
        <RadialGradient id={`${n}s`} cx="0.5" cy="0.5" r="0.5">
          <Stop offset="0" stopColor="#000000" stopOpacity={0.34} />
          <Stop offset="1" stopColor="#000000" stopOpacity={0} />
        </RadialGradient>
        <LinearGradient id={`${n}o`} x1="0" y1="0" x2="0" y2="1">
          <Stop offset="0" stopColor={soleColour} />
          <Stop offset="1" stopColor={shade(soleColour, 0.12)} />
        </LinearGradient>
        <LinearGradient id={`${n}m`} x1="0" y1="0" x2="0" y2="1">
          <Stop offset="0" stopColor={METAL_HI} />
          <Stop offset="0.5" stopColor={METAL} />
          <Stop offset="1" stopColor={shade(METAL, 0.25)} />
        </LinearGradient>
        <LinearGradient id={`${n}l`} x1="0" y1="0" x2="0" y2="1">
          <Stop offset="0" stopColor="#3A4250" />
          <Stop offset="1" stopColor="#10141B" />
        </LinearGradient>
      </Defs>
      <Ellipse cx={51} cy={shadowY} rx={g.flat ? 44 : 32} ry={g.flat ? 4 : 3.4} fill={`url(#${n}s)`} />
      {g.back ? <Path d={g.back} fill={shade(color, 0.22)} stroke={edge} strokeWidth={0.8} strokeLinejoin="round" /> : null}
      <Path d={g.body} fill={`url(#${n}b)`} stroke={edge} strokeWidth={0.9} strokeLinejoin="round" />
      <Path d={g.body} fill={`url(#${n}h)`} />
      {g.sole ? <Path d={g.sole} fill={`url(#${n}o)`} stroke={shade(soleColour, 0.2)} strokeWidth={0.7} strokeLinejoin="round" /> : null}
      {g.d(p).map((node, i) => (
        <React.Fragment key={i}>{node}</React.Fragment>
      ))}
    </Svg>
  );
}

/** One piece, drawn in code. Memoised: lists show dozens of them at once. */
export const Garment = memo(GarmentImpl);

export const GARMENT_TYPES = Object.keys(S);
