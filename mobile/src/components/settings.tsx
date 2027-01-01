import Feather from '@expo/vector-icons/Feather';
import React, { createContext, useContext } from 'react';
import { Pressable, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';

import { S, T, makeStyles, useColors } from '@/lib/theme';
import { tap, Txt, TILE_SCALE, useLargeText } from './ui';

// Quiet grouped lists for Profile and its sub-pages: a small caps label, then rows split by hairlines.

export function Section({ title, children, note }: { title?: string; children: React.ReactNode; note?: string }) {
  const C = useColors();
  const styles = useStyles();
  return (
    <View style={styles.section}>
      {title && (
        <Txt style={[T.label, { color: C.textFaint, marginBottom: S.xs }]} accessibilityRole="header">
          {title}
        </Txt>
      )}
      <View style={styles.list}>{children}</View>
      {note && (
        <Txt v="small" color={C.textFaint} style={{ marginTop: S.sm }}>
          {note}
        </Txt>
      )}
    </View>
  );
}

/** Inside a Group the lines are drawn between the rows, not by them. */
const InGroup = createContext(false);

/** Profile's sections: a heading, then rows with a hairline between them. Keep what belongs to one row in one child. */
export function Group({ title, children, style }: { title?: string; children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  const styles = useStyles();
  return (
    <View style={[title ? styles.group : null, style]}>
      {title && (
        <Txt v="h2" accessibilityRole="header" style={styles.groupTitle}>
          {title}
        </Txt>
      )}
      <InGroup.Provider value>
        {React.Children.toArray(children).map((row, i) => (
          <View key={React.isValidElement(row) ? row.key : i} style={i > 0 && styles.between}>
            {row}
          </View>
        ))}
      </InGroup.Provider>
    </View>
  );
}

export function Row({
  icon,
  label,
  hint,
  value,
  onPress,
  right,
  danger,
  disabled,
  chevron = !!onPress,
}: {
  icon?: keyof typeof Feather.glyphMap;
  label: string;
  hint?: string;
  value?: string;
  onPress?: () => void;
  right?: React.ReactNode;
  danger?: boolean;
  disabled?: boolean;
  chevron?: boolean;
}) {
  const C = useColors();
  const styles = useStyles();
  const color = danger ? C.danger : C.text;
  const large = useLargeText();
  const grouped = useContext(InGroup);
  const row = [styles.row, grouped && styles.rowGrouped];
  const body = (
    <>
      {icon && <Feather name={icon} size={19} color={danger ? C.danger : C.textDim} style={{ width: 22 }} />}
      <View style={{ flex: 1, minWidth: 0 }}>
        <Txt v="body" color={color}>
          {label}
        </Txt>
        {hint && (
          <Txt v="small" color={C.textFaint} numberOfLines={large ? undefined : 2}>
            {hint}
          </Txt>
        )}
      </View>
      {value !== undefined && (
        <Txt
          v="body"
          color={grouped ? C.muted : C.textDim}
          numberOfLines={grouped ? undefined : 1}
          maxFontSizeMultiplier={TILE_SCALE}
          style={[styles.value, grouped && styles.valueGrouped]}>
          {value}
        </Txt>
      )}
      {right}
      {chevron && <Feather name="chevron-right" size={18} color={C.textFaint} />}
    </>
  );
  if (!onPress) return <View style={[row, disabled && { opacity: 0.4 }]}>{body}</View>;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={value ? `${label}: ${value}` : label}
      disabled={disabled}
      onPress={() => {
        tap();
        onPress();
      }}
      style={({ pressed }) => [row, pressed && { opacity: 0.6 }, disabled && { opacity: 0.4 }]}>
      {body}
    </Pressable>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    section: { marginTop: S.xl },
    list: { borderTopWidth: 1, borderTopColor: C.line },
    row: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: S.md,
      minHeight: 56,
      paddingVertical: 10,
      borderBottomWidth: 1,
      borderBottomColor: C.line,
    },
    rowGrouped: { minHeight: 54, paddingVertical: 8, borderBottomWidth: 0 },
    valueGrouped: { maxWidth: '62%' },
    group: { marginTop: S.xxl },
    groupTitle: { marginBottom: 6 },
    between: { borderTopWidth: 1, borderTopColor: C.line },
    value: { maxWidth: '50%', textAlign: 'right' },
  }),
);
