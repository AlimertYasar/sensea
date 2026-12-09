import Svg, { Path } from 'react-native-svg';

/** Clothes hanger drawn like the Feather icons (24 grid, 2px round stroke) so it sits evenly beside them. */
export function HangerIcon({ size = 20, color }: { size?: number; color: string }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
      <Path d="M9.6 5.6A2.4 2.4 0 1 1 12 8V10.2" />
      <Path d="M12 10.2L2.4 17.4Q1.5 19.6 3.6 19.6H20.4Q22.5 19.6 21.6 17.4Z" />
    </Svg>
  );
}
