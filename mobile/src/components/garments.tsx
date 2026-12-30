import { Image } from 'expo-image';
import { memo } from 'react';
import { StyleSheet, View } from 'react-native';

import { GARMENT_PATTERNS } from '@/lib/garmentPatterns';
import { GARMENT_PHOTOS } from '@/lib/garmentPhotos';
import { basic } from '@/lib/garmentTypes';
import { luminance, tint } from '@/lib/theme';
import type { Pattern } from '@/lib/types';
import { Cloth } from './Cloth';

// Garment photos in any colour. Each type has two layers (see backend/evals/build_garments.py): the cloth's
// silhouette, tinted here with the piece's colour, and its folds, highlights and fixed parts (soles, metal) on top.

function hex6(c: string) {
  if (/^#[0-9a-f]{6}$/i.test(c)) return c;
  if (/^#[0-9a-f]{3}$/i.test(c)) return `#${c[1]}${c[1]}${c[2]}${c[2]}${c[3]}${c[3]}`;
  return '#8A8A8A';
}

/** Very dark cloth is lifted a little: folds stay visible and it doesn't sink into the dark tray. */
function clothColour(raw: string) {
  const color = hex6(raw);
  const lum = luminance(color);
  return lum < 0.04 ? tint(color, 0.15 * (1 - lum / 0.04)) : color;
}

/** Stripes and dots: light on dark cloth, dark on light cloth. */
function patternInk(pattern: Pattern, cloth: string) {
  if (luminance(hex6(cloth)) < 0.35) return '#F3EEE3';
  return pattern === 'pinstripe' ? '#4A6284' : pattern === 'breton' ? '#1F2C4A' : '#26262B';
}

type GarmentProps = {
  type: string;
  color: string;
  /** a print laid between the cloth and its folds; plain when this garment has no layer for it */
  pattern?: Pattern | null;
  size?: number;
  /** fill the whole square (trays); otherwise a small margin is kept around the piece */
  tight?: boolean;
};

function GarmentImpl({ type, color, pattern, size = 64, tight }: GarmentProps) {
  const shown = [type, basic(type)].find((k) => GARMENT_PHOTOS[k]) ?? 'tshirt';
  const [cloth, light] = GARMENT_PHOTOS[shown];
  const print = pattern ? GARMENT_PATTERNS[`${shown}-${pattern}`] : undefined;
  const inner = tight ? size : size * 0.92;
  return (
    <View style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }} pointerEvents="none">
      <View style={{ width: inner, height: inner }}>
        <Cloth source={cloth} color={clothColour(color)} />
        {print && pattern && (
          pattern === 'pinstripe' || pattern === 'dots' || pattern === 'breton'
            ? <Cloth source={print} color={patternInk(pattern, color)} />
            : <Image source={print} style={StyleSheet.absoluteFill} contentFit="contain" />
        )}
        <Image source={light} style={StyleSheet.absoluteFill} contentFit="contain" />
      </View>
    </View>
  );
}

/** One piece in its colour. Memoised: lists show dozens of them at once. */
export const Garment = memo(GarmentImpl);
