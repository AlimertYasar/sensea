import { Image } from 'expo-image';
import { StyleSheet } from 'react-native';

/** A garment's silhouette filled with one colour. */
export function Cloth({ source, color }: { source: number; color: string }) {
  return <Image source={source} tintColor={color} style={StyleSheet.absoluteFill} contentFit="contain" />;
}
