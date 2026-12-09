import Feather from '@expo/vector-icons/Feather';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import type { ReactNode } from 'react';
import { StyleSheet, useWindowDimensions, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { EMOTION_COLOR } from '@/lib/catalog';
import { useT } from '@/lib/i18n';
import { R, S, useColors } from '@/lib/theme';
import { isWeb } from '@/lib/web';
import { Txt } from './ui';

const ICON = require('../../assets/images/icon.png');

/**
 * Website layout. Phones (incl. every iPhone) get the app edge to edge; tablets get a centred column;
 * desktops get the app in a phone-sized frame next to a short introduction. Native apps render children as is.
 */
export function WebFrame({ children }: { children: ReactNode }) {
  const { width, height } = useWindowDimensions();
  const C = useColors();
  const t = useT();
  if (!isWeb) return <>{children}</>;
  // expo-router reports zero safe areas on the web; measure the real ones (notch, status bar,
  // home indicator) so nothing sits under the clock on iPhones.
  if (width < 600) return <SafeAreaProvider style={{ flex: 1 }}>{children}</SafeAreaProvider>;

  const wide = width >= 960;
  const frameH = wide ? Math.min(900, height - 48) : height;
  const host = typeof window !== 'undefined' ? window.location.host : 'sensea';

  return (
    <View style={[styles.page, { backgroundColor: C.bg }]}>
      <LinearGradient
        colors={[`${EMOTION_COLOR.happy}33`, `${EMOTION_COLOR.confident}22`, `${EMOTION_COLOR.calm}26`]}
        start={{ x: 0, y: 0 }}
        end={{ x: 1, y: 1 }}
        style={StyleSheet.absoluteFill}
      />
      {wide && (
        <View style={styles.intro}>
          <Image source={ICON} style={styles.logo} />
          <Txt v="display" style={{ marginTop: S.xl }}>
            Sensea
          </Txt>
          <Txt v="h3" color={C.textDim} style={{ marginTop: S.sm }}>
            {t.webTagline}
          </Txt>
          <View style={{ gap: S.md, marginTop: S.xl }}>
            {[t.webPoint1, t.webPoint2, t.webPoint3].map((p) => (
              <View key={p} style={styles.point}>
                <Feather name="check-circle" size={18} color={C.brandSoft} style={{ marginTop: 2 }} />
                <Txt v="body" style={{ flex: 1 }}>
                  {p}
                </Txt>
              </View>
            ))}
          </View>
          <View style={[styles.phone, { borderColor: C.line, backgroundColor: C.surface }]}>
            <Feather name="smartphone" size={20} color={C.text} />
            <View style={{ flex: 1 }}>
              <Txt v="bodySemi">{t.webOnPhone}</Txt>
              <Txt v="small" color={C.textDim}>
                {host} · {t.webAddToHome}
              </Txt>
            </View>
          </View>
        </View>
      )}
      <View
        style={[
          styles.frame,
          { height: frameH, backgroundColor: C.bg, borderColor: C.line },
          wide ? styles.frameWide : styles.frameTablet,
        ]}>
        {children}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 64, overflow: 'hidden' },
  intro: { width: 380 },
  logo: { width: 72, height: 72, borderRadius: 18 },
  point: { flexDirection: 'row', gap: 12 },
  phone: { flexDirection: 'row', alignItems: 'center', gap: 14, marginTop: S.xxl, padding: S.lg, borderRadius: R.card, borderWidth: 1 },
  frame: { overflow: 'hidden' },
  frameWide: {
    width: 410,
    borderRadius: 40,
    borderWidth: 1,
    shadowColor: '#000',
    shadowOpacity: 0.35,
    shadowRadius: 40,
    shadowOffset: { width: 0, height: 20 },
  },
  frameTablet: { width: 520, borderLeftWidth: 1, borderRightWidth: 1 },
});
