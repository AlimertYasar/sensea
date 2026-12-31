import * as WebBrowser from 'expo-web-browser';
import { Platform, Pressable, Text, type StyleProp, type ViewStyle } from 'react-native';

import { Txt } from './ui';
import { useT } from '@/lib/i18n';
import { useColors } from '@/lib/theme';

const SOURCES = 'https://developer.apple.com/weatherkit/data-source-attribution/';

/** Apple's rule for showing its weather: the name of the service and the way to its sources, next to it. */
export function WeatherCredit({ style }: { style?: StyleProp<ViewStyle> }) {
  const C = useColors();
  const t = useT();
  return (
    <Pressable
      accessibilityRole="link"
      accessibilityLabel={`Apple Weather, ${t.weatherSources}`}
      onPress={() => void WebBrowser.openBrowserAsync(SOURCES)}
      hitSlop={12}
      style={({ pressed }) => [{ alignSelf: 'flex-start' }, pressed && { opacity: 0.6 }, style]}>
      <Txt v="tiny" color={C.muted}>
        {/* the apple is a letter only Apple's own fonts have */}
        {Platform.OS === 'ios' ? <Text style={{ fontFamily: 'System' }}>{'\uF8FF Weather'}</Text> : 'Apple Weather'}
        {' · '}
        <Txt v="tiny" color={C.muted} style={{ textDecorationLine: 'underline' }}>
          {t.weatherSources}
        </Txt>
      </Txt>
    </Pressable>
  );
}
