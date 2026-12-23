import { Image } from 'expo-image';
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import { R, makeStyles } from '@/lib/theme';
import type { Outfit, OutfitItem } from '@/lib/types';
import { Garment } from './garments';
import { Tray } from './Tray';
import { TraySeats } from './TraySeats';

// The pieces on a lit tray, each in its own seat (lib/tray.ts).

const PAD_X = 0.03;
const PAD_Y = 0.02;

export function OutfitBoard({
  outfit,
  photos = {},
  cutouts = {},
}: {
  outfit: Outfit;
  photos?: Record<string, string>;
  cutouts?: Record<string, string>;
}) {
  const styles = useStyles();
  const [w, setW] = useState(0);
  const h = Math.round(w * 0.9);
  return (
    <Tray style={[styles.board, { height: h || 320 }]}>
      <View style={{ flex: 1, paddingHorizontal: PAD_X * w, paddingVertical: PAD_Y * w }} onLayout={(e) => setW(e.nativeEvent.layout.width)}>
        {w > 0 && (
          <TraySeats
            items={outfit.items}
            width={w * (1 - 2 * PAD_X)}
            height={h - 2 * PAD_Y * w}
            piece={(item, size) => <Piece item={item} size={size} photos={photos} cutouts={cutouts} />}
          />
        )}
      </View>
    </Tray>
  );
}

function Piece({ item, size, photos, cutouts }: { item: OutfitItem; size: number; photos: Record<string, string>; cutouts: Record<string, string> }) {
  const styles = useStyles();
  if (item.wardrobe_id && cutouts[item.wardrobe_id]) {
    // background-removed piece: lies on the tray like the garment photos
    return <Image source={{ uri: cutouts[item.wardrobe_id] }} style={[styles.cutout, { width: size * 0.92, height: size * 0.92 }]} contentFit="contain" />;
  }
  if (item.wardrobe_id && photos[item.wardrobe_id]) {
    return (
      <View style={[styles.polaroid, { width: size * 0.78 }]}>
        <Image source={{ uri: photos[item.wardrobe_id] }} style={styles.photo} contentFit="cover" />
      </View>
    );
  }
  return <Garment type={item.type} color={item.color_hex} size={size} tight />;
}

const useStyles = makeStyles((C) => StyleSheet.create({
  polaroid: {
    padding: 4,
    paddingBottom: 10,
    borderRadius: 10,
    backgroundColor: C.photoFrame,
    shadowColor: '#2A1B38',
    shadowOpacity: 0.18,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 3 },
    elevation: 3,
  },
  photo: { width: '100%', aspectRatio: 0.85, borderRadius: 7 },
  cutout: { shadowColor: '#000', shadowOpacity: 0.25, shadowRadius: 6, shadowOffset: { width: 0, height: 3 } },
  board: { borderRadius: R.board },
}));
