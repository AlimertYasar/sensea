import React from 'react';
import { View } from 'react-native';

import type { OutfitItem } from '@/lib/types';
import { traySeats } from '@/lib/tray';

/** Share of a seat's height for the small accessories above its main piece. */
const EXTRAS = 0.36;

/** An outfit's pieces in their fixed seats (see lib/tray.ts), filling `width` x `height`. */
export function TraySeats<I extends Pick<OutfitItem, 'slot' | 'type'> = OutfitItem>({
  items,
  max,
  width,
  height,
  piece,
}: {
  items: I[];
  max?: number;
  width: number;
  height: number;
  piece: (item: I, size: number) => React.ReactNode;
}) {
  const rows = traySeats(items, max).filter((r) => r.length);
  const rowH = height / Math.max(rows.length, 1);
  return rows.map((row, r) => {
    const cellW = width / row.length;
    return (
      <View key={r} style={{ height: rowH, flexDirection: 'row' }}>
        {row.map(({ main, extras }, i) => {
          const top = extras.length ? rowH * EXTRAS : 0;
          return (
            <View key={i} style={{ width: cellW, height: rowH }}>
              {top > 0 && (
                <View style={{ height: top, flexDirection: 'row', justifyContent: 'space-evenly', alignItems: 'center' }}>
                  {extras.map((x, k) => (
                    <React.Fragment key={k}>{piece(x, Math.min(top, cellW / extras.length))}</React.Fragment>
                  ))}
                </View>
              )}
              <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>{piece(main, Math.min(cellW, rowH - top) * 0.96)}</View>
            </View>
          );
        })}
      </View>
    );
  });
}
