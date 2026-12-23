import { Asset } from 'expo-asset';

/** A garment's silhouette filled with one colour: a CSS mask (sharper and lighter than expo-image's SVG tint filter). */
export function Cloth({ source, color }: { source: number; color: string }) {
  const mask = `url("${Asset.fromModule(source).uri}") center / contain no-repeat`;
  return <div style={{ position: 'absolute', inset: 0, backgroundColor: color, WebkitMask: mask, mask }} />;
}
