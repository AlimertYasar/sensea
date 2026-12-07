import { useEffect, useState } from 'react';
import { Platform, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useColors } from '@/lib/theme';
import { Txt } from './ui';

/** Website only: screen measurements, shown after tapping the version 5 times (for layout bug reports). */
export function LayoutInfo() {
  const C = useColors();
  const insets = useSafeAreaInsets();
  const [info, setInfo] = useState('');
  useEffect(() => {
    if (Platform.OS !== 'web') return;
    const read = () => {
      const root = document.getElementById('root');
      const r = (el: Element | null) => {
        if (!el) return '-';
        const b = el.getBoundingClientRect();
        return `${Math.round(b.top)}..${Math.round(b.bottom)}`;
      };
      const tab = [...document.querySelectorAll('[role="tablist"], [role="tab"]')].pop()?.parentElement ?? null;
      setInfo(
        [
          `inner ${innerWidth}x${innerHeight} · screen ${screen.width}x${screen.height}`,
          `vv ${Math.round(visualViewport?.height ?? 0)} · doc ${document.documentElement.clientHeight} · dpr ${devicePixelRatio}`,
          `standalone ${(navigator as any).standalone} / ${matchMedia('(display-mode: standalone)').matches}`,
          `insets t${insets.top} b${insets.bottom} l${insets.left} r${insets.right}`,
          `html ${r(document.documentElement)} body ${r(document.body)} root ${r(root)}`,
          `root style h=${root?.style.height || '-'} · body h=${document.body.style.height || '-'}`,
          `tabbar ${r(tab)}`,
          navigator.userAgent.replace(/^Mozilla\/5.0 /, ''),
        ].join('\n'),
      );
    };
    read();
    const id = setInterval(read, 1000);
    return () => clearInterval(id);
  }, [insets]);
  if (!info) return null;
  return (
    <View style={{ marginTop: 12, padding: 12, borderRadius: 12, backgroundColor: C.surface }}>
      <Txt v="tiny" color={C.textDim} selectable>
        {info}
      </Txt>
    </View>
  );
}
