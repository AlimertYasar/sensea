import Svg, { Path } from 'react-native-svg';

/** The three waves of the Sensea logo (same drawing as assets/images/icon-source.svg). */
const WAVES = [
  { d: 'M232 400C332 320 412 320 512 400S692 480 792 400', color: '#E9A23B' },
  { d: 'M232 520C332 440 412 440 512 520S692 600 792 520', color: '#D8674A' },
  { d: 'M232 640C332 560 412 560 512 640S692 720 792 640', color: '#B98BC9' },
];
const W = 632;
const H = 432;

/** The logo without its tile, cropped to the waves. In its own colours, or in one `color`. */
export function LogoMark({ width, color }: { width: number; color?: string }) {
  return (
    <Svg width={width} height={(width * H) / W} viewBox={`196 304 ${W} ${H}`} fill="none" strokeWidth={64} strokeLinecap="round">
      {WAVES.map((w) => (
        <Path key={w.color} d={w.d} stroke={color ?? w.color} />
      ))}
    </Svg>
  );
}
