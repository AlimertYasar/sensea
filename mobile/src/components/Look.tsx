import { Image } from 'expo-image';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';

import { STYLE_PREVIEW, STYLES } from '@/lib/catalog';
import { LOOK_PHOTOS } from '@/lib/lookPhotos';
import { styleLook } from '@/lib/styleQuiz';
import { makeStyles } from '@/lib/theme';
import type { Fit, Style } from '@/lib/types';
import { Garment } from './garments';

/** Width / height of the photos. */
export const LOOK_RATIO = 3 / 4;

/** A whole outfit on a model. A look without a photo yet (a style just added) falls back to its pieces. */
export function Look({ photo, pieces, size, style }: { photo: string | null; pieces: [string, string][]; size: number; style?: StyleProp<ViewStyle> }) {
  const styles = useStyles();
  const src = photo ? LOOK_PHOTOS[photo] : undefined;
  return (
    <View style={[styles.box, { width: size, height: size / LOOK_RATIO }, style]}>
      {src ? (
        <Image source={src} style={[StyleSheet.absoluteFill, styles.photo]} contentFit="cover" transition={120} />
      ) : (
        pieces.slice(0, 3).map(([type, color]) => <Garment key={type} type={type} color={color} size={size * 0.42} />)
      )}
    </View>
  );
}

/** The look that stands for a style, in the chosen clothing section. */
export function StyleLook({ value, fit, size, style }: { value: Style; fit: Fit; size: number; style?: StyleProp<ViewStyle> }) {
  const p = STYLE_PREVIEW[value];
  return <Look photo={styleLook(value, fit, STYLES)} pieces={p.garments.map((g, i) => [g, p.colors[i]])} size={size} style={style} />;
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    photo: { pointerEvents: 'none' }, // on the web a photo would be dragged instead of the card it is on
    box: { overflow: 'hidden', alignItems: 'center', justifyContent: 'center', backgroundColor: C.board },
  }),
);
