import Svg, { Circle, Path } from 'react-native-svg';

/** A painter's palette drawn like the Feather icons (24 grid, 2px round stroke). */
export function PaletteIcon({ size = 20, color }: { size?: number; color: string }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
      <Path d="M12 2.5C6.6 2.5 2.5 6.7 2.5 12S6.7 21.5 12 21.5C13.3 21.5 14 20.6 14 19.6C14 18.3 13 18 13 16.8C13 15.7 13.9 15 15 15H17.2C19.7 15 21.5 13.3 21.5 10.9C21.5 6.1 17.2 2.5 12 2.5Z" />
      {[[7, 12.5], [8.6, 8], [13, 6.6], [17, 9.4]].map(([x, y]) => (
        <Circle key={x} cx={x} cy={y} r={0.6} fill={color} />
      ))}
    </Svg>
  );
}
