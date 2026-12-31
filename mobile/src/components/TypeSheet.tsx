import Feather from '@expo/vector-icons/Feather';
import { useMemo, useState } from 'react';
import { FlatList, Pressable, StyleSheet, TextInput, useWindowDimensions, View } from 'react-native';

import { Garment } from '@/components/garments';
import { Sheet, tap, Txt } from '@/components/ui';
import { useT } from '@/lib/i18n';
import { R, S, T, makeStyles, useColors } from '@/lib/theme';
import { searchTypes, typeRows } from '@/lib/typeSearch';

/** Every garment type with a search field, for when the type read from the photo is not the right one. */
export function TypeSheet({ visible, ...rest }: { visible: boolean; onClose: () => void; types: string[]; value: string; color: string; onPick: (type: string) => void }) {
  const t = useT();
  return (
    <Sheet visible={visible} onClose={rest.onClose} title={t.pieceTypeAll}>
      {visible && <TypeList {...rest} />}
    </Sheet>
  );
}

function TypeList({ types, value, color, onPick }: { types: string[]; value: string; color: string; onPick: (type: string) => void }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const { width, height } = useWindowDimensions();
  const [query, setQuery] = useState('');
  const cols = Math.min(width, 560) < 380 ? 3 : 4;
  const searching = !!query.trim();
  const rows = useMemo(() => typeRows(searchTypes(types, query, t.garment, t.slot), cols, searching), [types, query, searching, cols, t]);

  return (
    // a fixed height: the sheet doesn't jump while the results get fewer
    <View style={{ height: Math.round(height * 0.7) }}>
      <View style={styles.search}>
        <Feather name="search" size={20} color={C.muted} />
        <TextInput
          keyboardAppearance={C.scheme}
          value={query}
          onChangeText={setQuery}
          placeholder={t.pieceTypeSearch}
          placeholderTextColor={C.muted}
          style={styles.input}
          accessibilityLabel={t.pieceTypeSearch}
          returnKeyType="search"
          autoCorrect={false}
          autoComplete="off"
          testID="type-search"
        />
        {query ? (
          <Pressable accessibilityRole="button" accessibilityLabel={t.outfitsClear} onPress={() => setQuery('')} style={styles.clear}>
            <Feather name="x" size={18} color={C.muted} />
          </Pressable>
        ) : null}
      </View>
      <FlatList
        testID="type-list"
        data={rows}
        keyExtractor={(r) => r.key}
        keyboardShouldPersistTaps="handled"
        keyboardDismissMode="on-drag"
        automaticallyAdjustKeyboardInsets
        contentContainerStyle={{ paddingBottom: S.xl }}
        initialNumToRender={8}
        ListEmptyComponent={
          <Txt v="body" color={C.textDim} style={{ marginTop: S.xl, textAlign: 'center' }} accessibilityLiveRegion="polite">
            {t.pieceTypeNone}
          </Txt>
        }
        renderItem={({ item }) =>
          item.title ? (
            <Txt v="h3" style={styles.title} accessibilityRole="header">
              {t.slot[item.title]}
            </Txt>
          ) : (
            <View style={styles.row}>
              {item.types?.map((g) => (
                <Pressable
                  key={g}
                  accessibilityRole="radio"
                  accessibilityState={{ checked: g === value }}
                  aria-checked={g === value}
                  onPress={() => {
                    tap();
                    onPick(g);
                  }}
                  style={({ pressed }) => [styles.tile, { width: `${100 / cols}%` }, pressed && { opacity: 0.7 }]}>
                  <View style={[styles.tileIn, g === value && styles.on]}>
                    <Garment type={g} color={color} size={48} />
                    <Txt v="tiny" color={g === value ? C.text : C.textDim} numberOfLines={3} maxFontSizeMultiplier={1.1} style={styles.name}>
                      {t.garment[g]}
                    </Txt>
                  </View>
                </Pressable>
              ))}
            </View>
          )
        }
      />
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    search: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 10,
      minHeight: 48,
      marginBottom: S.sm,
      paddingLeft: S.lg,
      paddingRight: S.xs,
      borderRadius: R.pill,
      borderWidth: 1,
      borderColor: C.outline,
    },
    input: { flex: 1, minHeight: 46, color: C.ink, ...T.body },
    clear: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center' },
    title: { marginTop: S.lg, marginBottom: S.sm },
    row: { flexDirection: 'row', marginHorizontal: -4 },
    tile: { padding: 4 },
    tileIn: { flex: 1, alignItems: 'center', gap: 4, paddingVertical: 8, borderRadius: 14, backgroundColor: C.surface, borderWidth: 2, borderColor: C.surface },
    on: { borderColor: C.brandSoft },
    name: { textAlign: 'center', paddingHorizontal: 2 },
  }),
);
