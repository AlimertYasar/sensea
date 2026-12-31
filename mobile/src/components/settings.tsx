import Feather from '@expo/vector-icons/Feather';
import React from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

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
        <Txt v="body" color={C.textDim} numberOfLines={1} maxFontSizeMultiplier={TILE_SCALE} style={styles.value}>
          {value}
        </Txt>
      )}
      {right}
      {chevron && <Feather name="chevron-right" size={18} color={C.textFaint} />}
    </>
  );
  if (!onPress) return <View style={[styles.row, disabled && { opacity: 0.4 }]}>{body}</View>;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={value ? `${label}: ${value}` : label}
      disabled={disabled}
      onPress={() => {
        tap();
        onPress();
      }}
      style={({ pressed }) => [styles.row, pressed && { opacity: 0.6 }, disabled && { opacity: 0.4 }]}>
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
    value: { maxWidth: '50%', textAlign: 'right' },
  }),
);
