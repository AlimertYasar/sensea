import { Image } from 'expo-image';
import { View } from 'react-native';

import { useColors } from '@/lib/theme';
import { tryonPhoto } from '@/lib/tryon';
import type { WardrobeItem } from '@/lib/types';

/** A wardrobe piece on the light board: the cleaned picture whole, an original photo filling the frame. */
export function PiecePic({ item, style }: { item?: WardrobeItem; style: object }) {
  const C = useColors();
  return (
    <View style={[{ backgroundColor: C.board, borderRadius: 16, overflow: 'hidden' }, style]}>
      {item && (
        <Image
          source={{ uri: item.cutoutUri ?? tryonPhoto(item) }}
          style={{ flex: 1, margin: item.cutoutUri ? 6 : 0 }}
          contentFit={item.cutoutUri ? 'contain' : 'cover'}
        />
      )}
    </View>
  );
}
