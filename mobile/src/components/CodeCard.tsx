import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { Button, Panel, Txt, useLargeText } from './ui';
import { copyText } from '@/lib/clipboard';
import { useT } from '@/lib/i18n';
import { S, useColors } from '@/lib/theme';

/** An invite code, large enough to read aloud, with "Copy" and whatever stands beside it. */
export function CodeCard({ label, code, children }: { label: string; code: string; children?: React.ReactNode }) {
  const C = useColors();
  const t = useT();
  const large = useLargeText();
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const back = setTimeout(() => setCopied(false), 2500);
    return () => clearTimeout(back);
  }, [copied]);
  return (
    <Panel style={{ marginTop: S.xl, gap: S.md, alignItems: 'center' }}>
      <Txt v="small" color={C.textDim}>
        {label}
      </Txt>
      <Txt v="display" selectable style={{ letterSpacing: 4 }} accessibilityLabel={code.split('').join(' ')}>
        {code}
      </Txt>
      <View style={{ flexDirection: large ? 'column' : 'row', gap: S.sm, alignSelf: 'stretch' }}>
        <Button
          label={copied ? t.copied : t.copy}
          icon={copied ? 'check' : 'copy'}
          kind="ghost"
          style={!large && { flex: 1 }}
          onPress={async () => setCopied(await copyText(code))}
        />
        {children}
      </View>
    </Panel>
  );
}
